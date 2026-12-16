#!/usr/bin/env python3
"""Group a trimmed log's warnings, errors and faults by signature.

Plain Python 3, no AI calls. Input is the output of log_trim.py (one line per entry, optionally with
a trailing " (xN)" repeat count and indented `    | ` continuation lines, plus its leading "# " header
lines, which are ignored here). A level marked `*` was inferred from the message wording.

    python3 log_digest.py trimmed.log -o digest.md
"""
import argparse
import re
import sys
from collections import OrderedDict

LINE_RE = re.compile(
    r"^(?P<date>\S+) (?P<time>\S+) (?P<level>[VDIWEF-]\*?) (?P<ids>\S+) (?P<tag>\S+?):"
    r"(?: (?P<msg>.*?))?(?:\s\(x(?P<repeat>\d+)\))?$"
)

NORMALIZE_PATTERNS = [
    (re.compile(r"0x[0-9a-fA-F]+"), "0xHEX"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,}\b"), "UUID"),
    (re.compile(r"<[0-9a-fA-F ]{8,}>"), "<DATA>"),
    (re.compile(r"\d+"), "N"),
]
REPORTED_LEVELS = ("W", "E", "F")
DETAIL_CHARS = 120


def normalize_message(msg):
    for pattern, placeholder in NORMALIZE_PATTERNS:
        msg = pattern.sub(placeholder, msg)
    return msg.strip()


def digest(lines):
    groups = OrderedDict()
    last = None
    for raw in lines:
        raw = raw.rstrip("\n")
        if raw.startswith("    | "):
            if last is not None and not last["detail"]:
                last["detail"] = raw[6:].strip()[:DETAIL_CHARS]
            continue
        last = None
        if raw.startswith("#") or not raw.strip():
            continue
        m = LINE_RE.match(raw)
        if not m or m.group("level").rstrip("*") not in REPORTED_LEVELS:
            continue
        level = m.group("level")
        tag = m.group("tag")
        signature = normalize_message(m.group("msg") or "")
        count = int(m.group("repeat") or 1)
        timestamp = " ".join(p for p in (m.group("date"), m.group("time")) if p != "-") or "no time"

        key = (level, tag, signature)
        if key not in groups:
            groups[key] = {"count": 0, "first": timestamp, "last": timestamp, "detail": ""}
        g = groups[key]
        g["count"] += count
        if timestamp < g["first"]:
            g["first"] = timestamp
        if timestamp > g["last"]:
            g["last"] = timestamp
        last = g

    return sorted(groups.items(), key=lambda kv: kv[1]["first"])


def cell(text):
    return text.replace("|", "\\|")


def render_markdown(rows):
    out = [
        "| Level | Tag | Signature | Count | First | Last | First detail line |",
        "|---|---|---|---|---|---|---|",
    ]
    for (level, tag, signature), g in rows:
        out.append(
            f"| {level} | {cell(tag)} | {cell(signature)} | {g['count']} | {g['first']} | {g['last']} "
            f"| {cell(g['detail'])} |"
        )
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("-o", "--output")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    rows = digest(lines)
    output = render_markdown(rows)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
