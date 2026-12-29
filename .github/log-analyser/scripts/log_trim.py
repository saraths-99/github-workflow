#!/usr/bin/env python3
"""Redact, then keep only a window around the issue time (and the app's process, if the log names it).

Plain Python 3, no AI calls, no network access. Testers can run this directly:

    python3 log_trim.py app.log --at "16:51:43" -o trimmed.log
    python3 log_trim.py app.log --at "2026-12-16 16:51:43" --before 300 --after 60 -o trimmed.log

The input is an ordinary app log (see log_format.py for what it reads): a timestamp, usually a level
and a tag, then the message, with lines of no timestamp (stack traces, dumped objects) kept with the
entry before them. No format flag is needed. Times are compared as written in the log, so give --at in
the log's own time zone.

Output: `# ` header lines, then one line per entry:
    DATE TIME LEVEL PID:TID TAG: message (xN)
with `-` for anything the log does not give, a `*` after a level that was inferred from the wording
(no level in the log), and each continuation line indented under its entry as `    | text`.
"""
import argparse
import sys

import log_format as lf

DEFAULT_NOISE_TAGS = frozenset()


def load_noise_tags(path, extra):
    tags = set(DEFAULT_NOISE_TAGS)
    tags.update(extra or [])
    if path:
        with open(path, encoding="utf-8") as f:
            for raw in f:
                tag = raw.strip()
                if tag and not tag.startswith("#"):
                    tags.add(tag)
    return tags


def tag_matches(entry_tag, wanted):
    """A tag matches by its whole text or by the part before a `:line` suffix (File.swift:12)."""
    return entry_tag in wanted or entry_tag.split(":", 1)[0] in wanted


def level_summary(entries):
    explicit = sum(1 for e in entries if not e["inferred"])
    inferred = sum(1 for e in entries if e["inferred"] and e["level"] != "-")
    return explicit, inferred, len(entries) - explicit - inferred


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("--process", help="keep only this process name, for logs that write Name[pid:tid]")
    parser.add_argument("--pid", help="keep only this process id; overrides --process")
    parser.add_argument("--at", help="issue time, HH:MM:SS or 'YYYY-MM-DD HH:MM:SS'; omit to skip the time window")
    parser.add_argument("--before", type=int, default=120, help="seconds before --at to keep")
    parser.add_argument("--after", type=int, default=30, help="seconds after --at to keep")
    parser.add_argument("--noise-tags-file", help="tags to drop unless they log an error, one per line")
    parser.add_argument("--extra-noise-tag", action="append", default=[])
    parser.add_argument("-o", "--output")
    args = parser.parse_args()

    at = None
    at_warning = None
    if args.at:
        try:
            at = lf.parse_at(args.at)
        except ValueError as exc:
            sys.exit(f"log_trim: {exc}")
    else:
        at_warning = "no --at given; time window skipped"
    noise_tags = load_noise_tags(args.noise_tags_file, args.extra_noise_tag)
    want_proc = args.process.lower() if args.process and not args.pid else None

    # One streaming pass: each entry is counted, then kept only if it survives every filter, so a log
    # of hundreds of MB is never held in memory.
    counts = lf.new_redaction_counts()
    skipped = {"without": 0}
    before_count = after_process_count = after_window_count = 0
    explicit = inferred = unleveled = 0
    first = last = None
    any_pid = False
    kept = []
    with open(args.input, encoding="utf-8-sig", errors="replace") as f:
        for e in lf.iter_log(f, counts, skipped):
            before_count += 1
            if e["secs"] is not None:
                first = first or e
                last = e
            if not e["inferred"]:
                explicit += 1
            elif e["level"] != "-":
                inferred += 1
            else:
                unleveled += 1
            any_pid = any_pid or bool(e["pid"])
            if e["pid"] and args.pid and e["pid"] != args.pid:
                continue
            if e["pid"] and want_proc and want_proc not in e["proc"].lower():
                continue
            after_process_count += 1
            if not lf.in_window(e, at, args.before, args.after):
                continue
            after_window_count += 1
            if e["level"] not in ("E", "F") and tag_matches(e["tag"], noise_tags):
                continue
            kept.append(e)

    timed = first is not None
    warnings = []
    if not timed and before_count:
        warnings.append("no timestamps recognised in this log; every line kept as its own entry and the time window skipped")
    elif skipped["without"]:
        warnings.append(f"{skipped['without']} lines carry no timestamp of their own (kept with the entry before them)")
    if (args.pid or args.process) and not any_pid:
        warnings.append("the log lines name no process (no Name[pid:tid]); process filter skipped")
    if at_warning:
        warnings.append(at_warning)
    log_range = f"{first['date']} {first['time']} .. {last['date']} {last['time']}".replace("  ", " ") if timed else "unknown"

    entries = kept
    after_noise_count = len(entries)
    entries = lf.fold_repeats(entries)
    after_fold_count = len(entries)

    header = [
        f"# log_trim: {before_count} entries -> {after_process_count} (process) -> {after_window_count} (window) "
        f"-> {after_noise_count} (noise tags dropped) -> {after_fold_count} (repeats folded)",
        f"# log covers: {log_range}",
        f"# levels in the log: {explicit} given, {inferred} inferred from the wording (marked *), {unleveled} unknown (-)",
        f"# redacted: {counts['TOKEN']} tokens, {counts['JWT']} JWTs, {counts['EMAIL']} emails",
    ]
    header += [f"# warning: {w}" for w in warnings]

    out_lines = []
    for e in entries:
        out_lines.extend(lf.format_entry(e))

    output = "\n".join(header + out_lines) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
