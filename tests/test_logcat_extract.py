"""Tests for .github/log-analyser/scripts/logcat_extract.py. Run: python3 -m unittest tests/test_logcat_extract.py"""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".github" / "log-analyser" / "scripts" / "logcat_extract.py"
LINE = "01-01 10:00:00.000  1000  1000 I App: hello\n"


def run(zip_path, outdir):
    return subprocess.run([sys.executable, str(SCRIPT), str(zip_path), "-o", str(outdir)], capture_output=True, text=True)


class ExtractTests(unittest.TestCase):
    def test_log_larger_than_the_old_200mb_cap_is_read(self):
        # 250 MB of text that compresses to a few hundred KB; the old cap refused anything over 200 MB.
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "big.zip"
            with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf, zf.open("logcat.txt", "w") as f:
                chunk = (LINE * 100000).encode()
                for _ in range(250 * 1024 * 1024 // len(chunk) + 1):
                    f.write(chunk)
            r = run(z, Path(d) / "out")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertGreater((Path(d) / "out" / "merged.txt").stat().st_size, 200 * 1024 * 1024)

    def test_several_files_are_merged_in_time_order(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "two.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("b.txt", "01-01 10:00:02.000  1  1 I T: second\n")
                zf.writestr("a.txt", "01-01 10:00:01.000  1  1 I T: first\n")
            r = run(z, Path(d) / "out")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((Path(d) / "out" / "merged.txt").read_text().count("first"), 1)
            self.assertLess(*[(Path(d) / "out" / "merged.txt").read_text().index(w) for w in ("first", "second")])

    def test_zip_with_no_log_fails(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "none.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("photo.png", "x")
            self.assertEqual(run(z, Path(d) / "out").returncode, 1)


if __name__ == "__main__":
    unittest.main()
