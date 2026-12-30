#!/usr/bin/env python3
"""Bounded, loss-preserving text/ZIP preparation, not a root-cause classifier.

Only sanitized evidence leaves this process. No archive member is extracted.
Redaction is best effort, not a data-loss-prevention guarantee. See policy.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile

VERSION = '1'
MAX_INPUT = 16 * 1024 * 1024
MAX_MEMBER = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_MEMBERS = 100
TEXT_SUFFIXES = {'.txt', '.log', '.stacktrace', '.crash'}


class EvidenceError(Exception):
    """Fixed safe message, never raw attachment data or raw exception text."""


def redact(text):
    # Keep line boundaries and exception/frame structure; redact values only.
    text = re.sub(r'(?i)\bBearer[ \t]+[^\s"\'<>]+', 'Bearer [REDACTED]', text)
    text = re.sub(r'\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',
                  '[REDACTED_JWT]', text)
    # Whole quoted values, including spaces, or unquoted scalar values.
    keys = (r'(?:access[_-]?token|refresh[_-]?token|id[_-]?token|token|'
            r'password|passwd|secret|api[_-]?key|authorization|cookie|'
            r'set-cookie|email|serial(?:number)?|device[_-]?(?:id|address)|'
            r'lock[_-]?(?:id|address)|ble[_-]?payload)')
    text = re.sub(r'(?i)(["\']?\b' + keys +
                  r'["\']?[ \t]*[:=][ \t]*)("[^"\n]*"|\'[^\'\n]*\'|[^\s,;}]+)',
                  lambda m: m[1] + '[REDACTED]', text)
    # URLs can embed credentials and arbitrary personal query/path values.
    text = re.sub(r'https?://[^\s<>"\']+', '[REDACTED_URL]', text)
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
                  '[REDACTED_EMAIL]', text)
    text = re.sub(r'(?i)\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b',
                  '[REDACTED_ADDRESS]', text)
    # Common compact device addresses; do not remove full Git hashes.
    text = re.sub(r'(?i)\b[0-9a-f]{12}\b', '[REDACTED_DEVICE_ID]', text)
    return text


def decode_text(data):
    try:
        text = data.decode('utf-8-sig', errors='strict')
    except UnicodeError:
        raise EvidenceError('non_utf8_text_requires_supported_export') from None
    if '\x00' in text or any(ord(c) < 32 and c not in '\r\n\t' for c in text):
        raise EvidenceError('binary_or_control_characters')
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if not text.strip():
        raise EvidenceError('empty_text')
    return text


def prepare(data, suffix, attachment_id):
    if not re.fullmatch(r'[0-9]+', attachment_id):
        raise EvidenceError('attachment_id_must_be_numeric')
    if not data or len(data) > MAX_INPUT:
        raise EvidenceError('input_empty_or_too_large')
    parts, warnings = [], []
    if suffix.lower() == '.zip':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_MEMBERS:
                    raise EvidenceError('too_many_archive_members')
                total = 0
                for index, info in enumerate(entries, 1):
                    # No member names enter model-visible outputs.
                    member = PurePosixPath(info.filename)
                    mode = info.external_attr >> 16
                    if (member.is_absolute() or '..' in member.parts
                            or '\\' in info.filename or ':' in info.filename
                            or '\x00' in info.filename or stat.S_ISLNK(mode)):
                        raise EvidenceError('unsafe_archive_member')
                    if info.flag_bits & 1:
                        raise EvidenceError('encrypted_archive')
                    if info.is_dir():
                        continue
                    if (info.file_size > MAX_MEMBER
                            or info.file_size / max(1, info.compress_size) > 200):
                        raise EvidenceError('archive_member_size_or_ratio_limit')
                    total += info.file_size
                    if total > MAX_TOTAL:
                        raise EvidenceError('archive_total_limit')
                    if member.suffix.lower() not in TEXT_SUFFIXES:
                        warnings.append({'member_index': index,
                                         'code': 'unsupported_member_skipped'})
                        continue
                    # Bounded read; do not trust declared size alone.
                    with archive.open(info) as stream:
                        payload = stream.read(MAX_MEMBER + 1)
                    if len(payload) > MAX_MEMBER:
                        raise EvidenceError('archive_member_size_limit')
                    parts.append((index, payload))
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
            raise EvidenceError('archive_unreadable_or_unsupported') from None
    elif suffix.lower() in TEXT_SUFFIXES:
        if len(data) > MAX_MEMBER:
            raise EvidenceError('text_size_limit')
        parts.append((1, data))
    else:
        raise EvidenceError('unsupported_export_format')
    if not parts:
        raise EvidenceError('no_supported_text_members')
    evidence = []
    for number, (member_index, payload) in enumerate(parts, 1):
        text = decode_text(payload)
        cleaned = redact(text)
        evidence.append({
            'evidence_id': f'event-{number:04d}',
            'file': f'event-{number:04d}.txt',
            'member_index': member_index,
            'source_sha256': hashlib.sha256(payload).hexdigest(),
            'sanitized_sha256': hashlib.sha256(cleaned.encode()).hexdigest(),
            'line_count': len(cleaned.splitlines()),
            'content': cleaned,
        })
    manifest = {
        'parser_version': VERSION,
        'attachment_id': attachment_id,
        'sha256': hashlib.sha256(data).hexdigest(),
        'status': 'needs_review' if warnings else 'prepared',
        'warnings': warnings,
        'coverage': ('One evidence file per supported input member; multiple events '
                     'inside a member remain intact. Evidence IDs are not Firebase '
                     'event IDs. No lines are trimmed or frames reordered.'),
        'redaction': 'best_effort_review_before_reporting',
        'evidence': [{k: v for k, v in e.items() if k != 'content'} for e in evidence],
    }
    return manifest, evidence


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path,
                        help='New directory; existing directories are never overwritten')
    parser.add_argument('--attachment-id', required=True)
    args = parser.parse_args(argv)
    try:
        if (args.input.is_symlink() or not args.input.is_file()
                or any(parent.is_symlink() for parent in args.input.parents)):
            raise EvidenceError('input_must_be_regular_file')
        if args.input.stat().st_size > MAX_INPUT:
            raise EvidenceError('input_too_large')
        with args.input.open('rb') as stream:
            data = stream.read(MAX_INPUT + 1)
        manifest, evidence = prepare(data, args.input.suffix, args.attachment_id)
        # Avoid stale/partial output reuse. Caller chooses a new run directory.
        if args.output_dir.exists() or args.output_dir.is_symlink():
            raise EvidenceError('output_directory_must_be_new')
        if any(p.is_symlink() for p in args.output_dir.parents):
            raise EvidenceError('output_parent_symlink')
        args.output_dir.mkdir(parents=True, mode=0o700)
        for item in evidence:
            (args.output_dir / item['file']).write_text(item['content'], encoding='utf-8')
        # Manifest is the completion marker, written last.
        (args.output_dir / 'manifest.json').write_text(
            json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'status': manifest['status'],
                          'evidence_files': len(evidence),
                          'warnings': len(manifest['warnings'])}))
        return 0
    except EvidenceError as exc:
        print(json.dumps({'status': 'blocked', 'error': str(exc)}), file=sys.stderr)
        return 2
    except (OSError, ValueError, zipfile.BadZipFile):
        # Never echo exception text: it can contain raw member names/content.
        print(json.dumps({'status': 'blocked', 'error': 'io_or_parse_failure'}),
              file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
