"""Synthetic fixtures only. Parser tests do not validate LLM root-cause accuracy."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / '.github/log-analyser/scripts' / 'crashlytics_extract.py'
spec = importlib.util.spec_from_file_location('crashlytics_extract', SCRIPT)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

TRACE = ('Fatal Exception: java.lang.IllegalStateException: missing state\n'
         '    at example.Controller.render(Controller.kt:42)\n'
         'Caused by: java.lang.NullPointerException\n'
         '    at example.Store.read(Store.kt:17)\n'
         '    Suppressed: java.io.IOException: connection closed\n'
         'main (waiting)\n    at java.lang.Object.wait(Native Method)\n')


def archive(items):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, data in items:
            z.writestr(name, data)
    return out.getvalue()


class ExtractTests(unittest.TestCase):
    def test_preserves_frames_causes_suppressed_threads(self):
        manifest, events = p.prepare(TRACE.encode(), '.txt', '123')
        self.assertEqual(events[0]['content'], TRACE)
        self.assertEqual(events[0]['line_count'], 7)
        self.assertEqual(manifest['status'], 'prepared')

    def test_normalizes_crlf_without_discarding_lines(self):
        _, events = p.prepare(TRACE.replace('\n', '\r\n').encode(), '.log', '123')
        self.assertEqual(events[0]['content'], TRACE)

    def test_redacts_sensitive_values_but_not_stack_frames(self):
        text = TRACE + ('Bearer abc.def\nemail=user@example.test\n'
                        'token=supersecret\n"password": "two words"\n'
                        'deviceAddress=aa:bb:cc:dd:ee:ff\n'
                        'https' + '://' + 'example.test/user/alice?secret=value\n'
                        'eyJabc.def.ghi\n')
        _, events = p.prepare(text.encode(), '.txt', '123')
        safe = events[0]['content']
        for value in ['abc.def', 'user@example.test', 'supersecret', 'two words',
                      'aa:bb:cc:dd:ee:ff', 'https' + '://', 'eyJabc.def.ghi']:
            self.assertNotIn(value, safe)
        self.assertIn('Controller.kt:42', safe)
        self.assertEqual(len(text.splitlines()), len(safe.splitlines()))

    def test_empty_sensitive_value_does_not_consume_next_frame(self):
        text = 'token=\n' + TRACE
        _, events = p.prepare(text.encode(), '.txt', '123')
        self.assertIn(TRACE, events[0]['content'])
        self.assertEqual(len(text.splitlines()), len(events[0]['content'].splitlines()))

    def test_zip_keeps_reports_separate(self):
        manifest, events = p.prepare(archive([('a.txt', TRACE), ('b.log', TRACE)]),
                                     '.zip', '123')
        self.assertEqual(len(events), 2)
        self.assertNotEqual(events[0]['file'], events[1]['file'])
        self.assertNotIn('content', manifest['evidence'][0])

    def test_multi_event_member_remains_intact(self):
        text = TRACE + '\nNEXT EVENT\n' + TRACE
        _, events = p.prepare(text.encode(), '.txt', '123')
        self.assertEqual(events[0]['content'], text)

    def test_marks_skipped_unsupported_member(self):
        m, _ = p.prepare(archive([('a.txt', TRACE), ('image.png', b'fake')]), '.zip', '123')
        self.assertEqual(m['status'], 'needs_review')
        self.assertEqual(m['warnings'][0]['code'], 'unsupported_member_skipped')

    def test_does_not_expose_member_names(self):
        m, events = p.prepare(archive([('user@example.test.txt', TRACE)]), '.zip', '123')
        self.assertNotIn('user@example.test', json.dumps(m))
        self.assertNotIn('user@example.test', json.dumps(events))

    def test_rejects_traversal_and_absolute_members(self):
        for name in ['../a.txt', '/a.txt', 'x/../../a.txt', 'C:/a.txt', 'a\\b.txt']:
            with self.subTest(name=name), self.assertRaises(p.EvidenceError):
                p.prepare(archive([(name, TRACE)]), '.zip', '123')

    def test_rejects_symlink_member(self):
        entry = zipfile.ZipInfo('link.txt')
        entry.external_attr = (0o120777 << 16)
        with self.assertRaises(p.EvidenceError):
            p.prepare(archive([(entry, 'target')]), '.zip', '123')

    def test_rejects_many_members(self):
        data = archive([(f'{i}.txt', 'x') for i in range(p.MAX_MEMBERS + 1)])
        with self.assertRaises(p.EvidenceError):
            p.prepare(data, '.zip', '123')

    def test_rejects_compression_bomb_ratio(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('a.txt', 'a' * 100000)
        with self.assertRaises(p.EvidenceError):
            p.prepare(out.getvalue(), '.zip', '123')

    def test_rejects_unsupported_and_corrupt_formats(self):
        for data, suffix in [(b'pdf', '.pdf'), (b'invalid', '.zip')]:
            with self.subTest(suffix=suffix), self.assertRaises(p.EvidenceError):
                p.prepare(data, suffix, '123')

    def test_rejects_undecodable_binary_empty_and_controls(self):
        for data in [b'\xff', b'\x00', b'   ', b'\x1b[31m', b'']:
            with self.subTest(data=data), self.assertRaises(p.EvidenceError):
                p.prepare(data, '.txt', '123')

    def test_rejects_no_supported_members(self):
        with self.assertRaises(p.EvidenceError):
            p.prepare(archive([('a.json', '{}')]), '.zip', '123')

    def test_rejects_non_numeric_attachment_id(self):
        with self.assertRaises(p.EvidenceError):
            p.prepare(TRACE.encode(), '.txt', '../bad')

    def test_sha_changes_on_input_change(self):
        first, _ = p.prepare(TRACE.encode(), '.txt', '123')
        second, _ = p.prepare((TRACE + 'x').encode(), '.txt', '123')
        self.assertNotEqual(first['sha256'], second['sha256'])

    def test_parser_never_decides_ownership_or_fix(self):
        m, _ = p.prepare(TRACE.encode(), '.txt', '123')
        self.assertNotIn('decision', m)
        self.assertNotIn('root_cause', m)

    def test_output_is_new_and_manifest_is_completion_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'input.txt'; source.write_text(TRACE)
            target = root / 'out'
            args = ['--input', str(source), '--output-dir', str(target), '--attachment-id', '123']
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(p.main(args), 0)
                self.assertEqual(p.main(args), 2)
            manifest = json.loads((target / 'manifest.json').read_text())
            self.assertEqual(manifest['evidence'][0]['file'], 'event-0001.txt')

    def test_cli_failure_does_not_leak_sensitive_source_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'secret@example.test.pdf'; source.write_bytes(b'pdf')
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = p.main(['--input', str(source), '--output-dir', str(root / 'out'),
                               '--attachment-id', '123'])
            self.assertEqual(code, 2)
            self.assertNotIn('secret@example.test', stderr.getvalue())
            self.assertFalse((root / 'out').exists())


if __name__ == '__main__':
    unittest.main()
