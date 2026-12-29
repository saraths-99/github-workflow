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
import codecs
import sys
import zipfile
from pathlib import Path

import log_format as lf

TEXT_SUFFIXES = {".txt", ".log"}
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024  # zip-bomb guard: total bytes actually extracted
CHUNK = 1024 * 1024


def iter_text(f, budget=None, name=""):
    """Decode a binary stream a chunk at a time, as UTF-8 (a byte-order mark is dropped) or UTF-16.
    `budget`, if given, is a one-item list of the bytes still allowed, charged with what is really
    read (a zip header can understate its size); running out raises ValueError."""
    decoder = None
    while True:
        chunk = f.read(CHUNK)
        if not chunk:
            break
        if budget is not None:
            budget[0] -= len(chunk)
            if budget[0] < 0:
                raise ValueError(f"{name}: extracted size exceeds the {MAX_TOTAL_BYTES} byte cap")
        if decoder is None:
            utf16 = chunk.startswith((b"\xff\xfe", b"\xfe\xff"))
            decoder = codecs.getincrementaldecoder("utf-16" if utf16 else "utf-8-sig")(errors="replace")
        yield decoder.decode(chunk)
    if decoder is not None:
        tail = decoder.decode(b"", final=True)
        if tail:
            yield tail


def write_text(chunks, out_path):
    """Write the text chunks to out_path, making sure the file ends with a newline."""
    last = "\n"
    with open(out_path, "w", encoding="utf-8", newline="") as out:
        for text in chunks:
            if text:
                out.write(text)
                last = text[-1]
        if last != "\n":
            out.write("\n")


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


def select_members(zf):
    """The .txt/.log members to extract, plus a manifest of what was skipped and why."""
    members, manifest, total = [], [], 0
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
        members.append(info)
    return members, manifest


def extract_zip(zip_path, out_path):
    """Write the zip's log text to out_path. One file is streamed straight to disk, so a 450 MB log
    never sits in memory; several files are merged chronologically, which does hold them in memory."""
    with zipfile.ZipFile(zip_path) as zf:
        members, manifest = select_members(zf)
        if not members:
            return False, manifest
        budget = [MAX_TOTAL_BYTES]
        if len(members) == 1:
            info = members[0]
            with zf.open(info) as f:
                write_text(iter_text(f, budget, info.filename), out_path)
            manifest.append(f"included {info.filename} ({info.file_size} bytes)")
            return True, manifest
        blocks = []
        for info in members:
            with zf.open(info) as f:
                text = "".join(iter_text(f, budget, info.filename))
            blocks.append(text.splitlines(keepends=True))
            manifest.append(f"included {info.filename} ({info.file_size} bytes)")
    merged = merge_chronologically(blocks)
    manifest.append(f"merged {len(blocks)} files in chronological order into merged.txt")
    write_text((line if line.endswith("\n") else line + "\n" for line in merged), out_path)
    return True, manifest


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
        out_path = outdir / "merged.txt"
        try:
            ok, manifest = extract_zip(in_path, out_path)
        except ValueError as e:
            sys.stderr.write(f"log_extract: {e}\n")
            sys.exit(1)
        if not ok:
            sys.stderr.write("log_extract: no .txt/.log files found in zip\n")
            for line in manifest:
                sys.stderr.write(f"  {line}\n")
            sys.exit(1)
    elif suffix in TEXT_SUFFIXES:
        out_path = outdir / in_path.name
        if out_path.resolve() != in_path.resolve():  # already in place: nothing to copy
            with open(in_path, "rb") as f:
                write_text(iter_text(f), out_path)
        manifest = [f"copied {in_path.name} as UTF-8 text ({in_path.stat().st_size} bytes)"]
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
