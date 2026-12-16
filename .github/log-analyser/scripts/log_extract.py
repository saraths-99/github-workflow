#!/usr/bin/env python3
"""Normalize a raw log attachment into one plain-text file log_trim.py can read.

Handles two attachment shapes:
  - A plain .txt/.log file -- copied through as UTF-8 text (a byte-order mark or UTF-16 is decoded).
  - A .zip containing one or more .txt/.log files -- extracted and, if more than one, merged in
    chronological order (by each line's own timestamp; a line with no timestamp of its own, e.g. a
    stack-trace continuation, stays attached to the timestamped line before it). Entries a Mac adds
    to a zip (__MACOSX/, ._name, .DS_Store) are skipped.

Plain Python 3, no AI calls, no network access, no shell-outs (uses the stdlib zipfile module, not
`unzip`). Guards against zip-slip paths and zip bombs. Never prints log content -- only the
resulting file path and a short per-entry manifest (name, size, included/skipped + why), so the
agent calling this script can report what happened without reading raw log text itself.

    python3 log_extract.py attachment.zip -o .logs/<ticket-id>/raw/extracted
    python3 log_extract.py attachment.txt -o .logs/<ticket-id>/raw/extracted
"""
import argparse
import sys
import zipfile
from pathlib import Path

import log_format as lf

TEXT_SUFFIXES = {".txt", ".log"}
MAX_TOTAL_BYTES = 200 * 1024 * 1024  # zip-bomb guard


def decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


def merge_chronologically(blocks):
    """blocks: one list-of-lines per extracted file, each in its original order."""
    groups = []  # [sort key or None, file_index, group_index, [lines]]
    for file_index, lines in enumerate(blocks):
        current = None
        for line in lines:
            key = lf.sort_key(line)
            if key is not None:
                current = [key, file_index, len(groups), [line]]
                groups.append(current)
            elif current is not None:
                current[3].append(line)
            else:
                groups.append([None, file_index, len(groups), [line]])
    groups.sort(key=lambda g: (g[0] is None, g[0] or "", g[1], g[2]))
    merged = []
    for _, _, _, lines in groups:
        merged.extend(lines)
    return merged


def safe_member_path(name):
    norm = Path(name.replace("\\", "/"))
    return not norm.is_absolute() and ".." not in norm.parts


def mac_junk(name):
    path = Path(name.replace("\\", "/"))
    return "__MACOSX" in path.parts or path.name.startswith("._") or path.name == ".DS_Store"


def extract_zip(zip_path):
    blocks, manifest, total = [], [], 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if not safe_member_path(name):
                manifest.append(f"skipped {name}: unsafe path")
                continue
            if mac_junk(name):
                manifest.append(f"skipped {name}: Mac metadata, not a log")
                continue
            if Path(name).suffix.lower() not in TEXT_SUFFIXES:
                manifest.append(f"skipped {name}: not a .txt/.log file")
                continue
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                manifest.append(f"stopped at {name}: extracted size would exceed the {MAX_TOTAL_BYTES} byte cap")
                break
            with zf.open(info) as f:
                text = decode(f.read())
            blocks.append(text.splitlines(keepends=True))
            manifest.append(f"included {name} ({info.file_size} bytes)")
    return blocks, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("-o", "--outdir", required=True)
    args = parser.parse_args()

    in_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    suffix = in_path.suffix.lower()

    if suffix == ".zip":
        blocks, manifest = extract_zip(in_path)
        if not blocks:
            sys.stderr.write("log_extract: no .txt/.log files found in zip\n")
            for line in manifest:
                sys.stderr.write(f"  {line}\n")
            sys.exit(1)
        merged = blocks[0] if len(blocks) == 1 else merge_chronologically(blocks)
        if len(blocks) > 1:
            manifest.append(f"merged {len(blocks)} files in chronological order into merged.txt")
        out_path = outdir / "merged.txt"
        with open(out_path, "w", encoding="utf-8") as f:
            f.writelines(line if line.endswith("\n") else line + "\n" for line in merged)
    elif suffix in TEXT_SUFFIXES:
        text = decode(in_path.read_bytes())
        out_path = outdir / in_path.name
        out_path.write_text(text, encoding="utf-8")
        manifest = [f"copied {in_path.name} as UTF-8 text ({len(text)} chars)"]
    else:
        sys.stderr.write(
            f"log_extract: unsupported input type '{suffix or in_path.name}' "
            "(expected .txt, .log or .zip)\n"
        )
        sys.exit(1)

    print(f"# log_extract: wrote {out_path}")
    for line in manifest:
        print(f"# {line}")


if __name__ == "__main__":
    main()
