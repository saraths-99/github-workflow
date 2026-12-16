#!/usr/bin/env python3
"""Pull back the context a trimmed log leaves out, as one small redacted report.

log_trim.py keeps only a window around the issue time (and the app's process when the log names
one); log_digest.py then keeps only warnings, errors and faults. That is right for finding the
errors and wrong for explaining them: what the app was doing just before, the app being launched,
backgrounded or killed, the Bluetooth state changing, whether the same error was already happening
an hour earlier, and the app, phone, iOS and firmware versions are all outside what it shows. This
reads the full extracted log again and returns just those things, capped, redacted the same way.

Plain Python 3, no AI calls, no network access:

    python3 log_context.py extracted.log --at "16:51:43" \\
        --tag BLEManager --tag LockService --grep "status=133" -o context.md

Sections, always in this order:
  Log boundaries     first and last line, the line nearest the issue time, gaps with nothing logged
  Environment        version, device, iOS, firmware and Bluetooth-state lines (best effort)
  App lifecycle      launch, background/foreground, termination, crash, memory-warning and Bluetooth
                     power-state lines, from anywhere in the log
  Lead-up            every level, in the window around --at, for the given --tag/--grep
                     (default: every warning and error)
  How often          per-minute counts over the whole log for each --tag/--grep, and for errors, so
                     a chronic error can be told from one that began at the issue time

A line written `File.swift:12` has the tag `File.swift:12`; --tag File.swift matches it. Environment
and lifecycle matching is by fixed patterns; finding nothing there is not proof the log holds nothing.
Output is capped by --max-lines per section, keeping the lines nearest --at. A `*` after a level
means it was inferred from the message wording, because the log gives none.
"""
import argparse
import re
import sys
from collections import Counter

import log_format as lf

ENV_PATTERNS = re.compile(
    r"(?i)\b(app ?version|version ?name|build ?(?:number|version)|CFBundle\w*|bundle ?version|"
    r"device ?model|model ?name|model:|environment:|machine|iPhone ?\d+(?:,\d+)?|iPad\d+,\d+|iOS:? ?\d+(?:\.\d+)*|iPadOS|"
    r"system ?(?:name|version)|os ?version|sdk ?version|firmware|fw[ _-]?version|hardware ?version|"
    r"bootloader|mtu|bond(?:ed|ing)? ?state|CBManager(?:State|Authorization)|"
    r"bluetooth (?:state|authori[sz]ation|permission)|authori[sz]ation ?status|"
    r"permission.*(?:granted|denied|authori[sz]ed|not ?determined)|low ?power ?mode|"
    r"background ?app ?refresh|time ?zone|locale)\b"
)
LIFECYCLE = re.compile(
    r"(?i)(terminating app|uncaught exception|fatal ?error|EXC_[A-Z_]+|SIG(?:ABRT|SEGV|BUS|ILL|TRAP|KILL)|"
    r"0x8badf00d|jetsam|watchdog|memory warning|didReceiveMemoryWarning|applicationWillTerminate|"
    r"willTerminate|sceneDidDisconnect|applicationDidEnterBackground|applicationWillEnterForeground|"
    r"sceneDidEnterBackground|sceneWillEnterForeground|didEnterBackground|willEnterForeground|"
    r"didBecomeActive|willResignActive|didFinishLaunching|app (?:launched|launch|started|terminated|crashed)|"
    r"launching app|crash(?:ed)?\b|centralManagerDidUpdateState|CBManagerState|willRestoreState|"
    r"state restoration|bluetooth (?:is )?(?:powered|turned) (?:on|off)|poweredOff|poweredOn)"
)
MAX_LINE = 300


def fmt(e):
    ids = f" {e['pid']}:{e['tid']}" if e["pid"] and e["tid"] else (f" {e['pid']}" if e["pid"] else "")
    level = e["level"] + ("*" if e["inferred"] and e["level"] != "-" else "")
    tag = f"{e['tag']}: " if e["tag"] else ""
    when = f"{e['date']} {e['time']}".strip() or "no time"
    text = f"{when}{ids} {level} {tag}{lf.display_msg(e)}"
    return text if len(text) <= MAX_LINE else text[:MAX_LINE] + " ..."


def entry_text(e):
    return lf.search_text(e)


def keep_nearest(entries, at, limit):
    """At most `limit` entries, those nearest the issue time, back in log order. Also returns how many were cut."""
    if len(entries) <= limit:
        return entries, 0
    chosen = sorted(range(len(entries)), key=lambda i: lf.distance(entries[i], at))[:limit]
    return [entries[i] for i in sorted(chosen)], len(entries) - limit


def section_boundaries(entries, timed, without_ts, at, gap):
    out = ["## Log boundaries"]
    if not entries:
        return out + ["No readable log lines."]
    if not timed:
        return out + [f"- {len(entries):,} lines, none with a timestamp I could read, so no time window, "
                      f"gaps or per-minute counts are possible"]
    first, last = timed[0], timed[-1]
    out.append(f"- First line: {first['date']} {first['time']} · last line: {last['date']} {last['time']}".replace("  ", " "))
    out.append(f"- Entries read: {len(timed):,} timed, {len(entries) - len(timed):,} with no time "
               f"({without_ts:,} lines had no timestamp of their own and were kept with the entry before)")
    procs = sorted({e["proc"] for e in entries if e["proc"]})
    if procs:
        out.append("- Processes named in the log: " + ", ".join(procs))
    if at is not None:
        nearest = min(timed, key=lambda e: lf.distance(e, at))
        out.append(f"- Line nearest the issue time: {nearest['date']} {nearest['time']} "
                   f"({lf.distance(nearest, at)} s away)".replace("  ", " "))
    gaps = []
    for a, b in zip(timed, timed[1:]):
        delta = lf.delta(a["date"], a["secs"], b["date"], b["secs"])
        if delta >= gap:
            gaps.append((a, b, delta))
    for a, b, delta in gaps[:10]:
        out.append(f"- Gap of {delta} s between {a['date']} {a['time']} and {b['date']} {b['time']}: "
                   f"nothing was logged, or the capture lost it".replace("  ", " "))
    if len(gaps) > 10:
        out.append(f"- {len(gaps) - 10} more gaps not shown")
    return out


def section_environment(entries, limit):
    seen, hits = set(), []
    for e in entries:
        text = lf.search_text(e, with_continuation=True)
        if ENV_PATTERNS.search(text) and text not in seen:
            seen.add(text)
            hits.append(e)
    shown, cut = hits[:limit], max(len(hits) - limit, 0)
    out = ["## Environment (best effort: absence is not proof)"]
    for e in shown:
        out.append(fmt(e))
        out += [f"    | {c}" for c in e["cont"][:8]]
    out += [] if shown else ["Nothing matched the version, device, iOS, firmware or Bluetooth-state patterns."]
    if cut:
        out.append(f"... {cut} more distinct lines not shown")
    return out


def section_lifecycle(entries, limit):
    hits = [e for e in entries if LIFECYCLE.search(entry_text(e))]
    shown, cut = hits[:limit], max(len(hits) - limit, 0)
    out = ["## App lifecycle"]
    out += [fmt(e) for e in shown] or ["No launch, background, termination, crash, memory-warning or Bluetooth power-state lines found."]
    if cut:
        out.append(f"... {cut} more lines not shown")
    return out


def matcher(tags, greps):
    tag_set = {t.strip() for t in tags}
    patterns = [re.compile(g) for g in greps]
    return lambda e: (e["tag"] in tag_set or e["tag"].split(":", 1)[0] in tag_set
                      or any(p.search(lf.search_text(e)) for p in patterns))


def section_leadup(entries, tags, greps, at, lead, tail, limit):
    out = [f"## Lead-up and aftermath ({lead} s before to {tail} s after the issue time; every level)"]
    if at is None:
        return out + ["No --at given (or the log has no timestamps), so no window."]
    window = [e for e in entries if e["secs"] is not None and lf.in_window(e, at, lead, tail)]
    if tags or greps:
        wanted = matcher(tags, greps)
        picked = [e for e in window if wanted(e)]
        out.append(f"Selected by tag/pattern: {', '.join(list(tags) + list(greps))}")
    else:
        picked = [e for e in window if e["level"] in ("W", "E", "F")]
        out.append("No --tag or --grep given: every warning and error in the window.")
    shown, cut = keep_nearest(picked, at, limit)
    out += [fmt(e) for e in shown] or ["Nothing matched in the window."]
    if cut:
        out.append(f"... {cut} more lines not shown (the {limit} nearest the issue time were kept)")
    return out


def minute_key(e):
    return f"{e['date']} {e['time'][:5]}".strip()


def histogram(title, selected, at, rows=12, near_min=5):
    out = [f"### {title}"]
    selected = [e for e in selected if e["secs"] is not None]
    if not selected:
        return out + ["Never seen in the log."]
    per_min = Counter(minute_key(e) for e in selected)
    near = {}
    if at is not None:
        for e in selected:
            if lf.distance(e, at) <= near_min * 60:
                near[minute_key(e)] = per_min[minute_key(e)]
    top = dict(per_min.most_common(rows))
    keys = sorted({**top, **near})
    out.append(f"- {len(selected):,} lines, first {minute_key(selected[0])}, last {minute_key(selected[-1])}, "
               f"in {len(per_min)} different minutes")
    out += [f"  {k}  {per_min[k]:,}" for k in keys]
    if len(per_min) > len(keys):
        out.append(f"  ... {len(per_min) - len(keys)} other minutes with fewer lines")
    return out


def section_frequency(entries, tags, greps, at):
    out = ["## How often (per minute, whole log; busiest minutes and those within 5 minutes of the issue)"]
    for tag in tags:
        want = tag.strip()
        out += histogram(f"Tag {tag}", [e for e in entries if e["tag"] == want or e["tag"].split(":", 1)[0] == want], at)
    for g in greps:
        p = re.compile(g)
        out += histogram(f"Pattern {g}", [e for e in entries if p.search(lf.search_text(e))], at)
    out += histogram("Errors and faults", [e for e in entries if e["level"] in ("E", "F")], at)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="the extracted raw log (output of log_extract.py)")
    parser.add_argument("--process", help="only this process name, for logs that write Name[pid:tid]")
    parser.add_argument("--pid", help="only this process id; overrides --process")
    parser.add_argument("--at", help="issue time, HH:MM:SS or 'YYYY-MM-DD HH:MM:SS'")
    parser.add_argument("--lead", type=int, default=300, help="seconds before --at for the lead-up (default 300)")
    parser.add_argument("--tail", type=int, default=60, help="seconds after --at (default 60)")
    parser.add_argument("--tag", action="append", default=[], help="a tag to follow; repeatable")
    parser.add_argument("--grep", action="append", default=[], help="a regex on the message to follow; repeatable")
    parser.add_argument("--gap", type=int, default=60, help="report gaps of at least this many seconds (default 60)")
    parser.add_argument("--max-lines", type=int, default=150, help="cap per section (default 150)")
    parser.add_argument("-o", "--output")
    args = parser.parse_args(argv)

    with open(args.input, encoding="utf-8-sig", errors="replace") as f:
        raw_lines = f.readlines()
    counts = lf.new_redaction_counts()
    entries, without_ts = lf.parse_log(raw_lines, counts)
    note = ""
    if args.pid or args.process:
        if not any(e["pid"] for e in entries):
            note = "the log lines name no process; process filter skipped"
        elif args.pid:
            entries = [e for e in entries if not e["pid"] or e["pid"] == args.pid]
        else:
            want = args.process.lower()
            entries = [e for e in entries if not e["pid"] or want in e["proc"].lower()]
    timed = [e for e in entries if e["secs"] is not None]
    try:
        at = lf.parse_at(args.at) if args.at else None
    except ValueError as exc:
        sys.exit(f"log_context: {exc}")

    head = [f"# log_context: {len(entries):,} entries read from {args.input}",
            f"# redacted: {counts['TOKEN']} tokens, {counts['JWT']} JWTs, {counts['EMAIL']} emails"]
    if note:
        head.append(f"# warning: {note}")
    parts = [
        head,
        section_boundaries(entries, timed, without_ts, at, args.gap),
        section_environment(entries, args.max_lines),
        section_lifecycle(entries, args.max_lines),
        section_leadup(entries, args.tag, args.grep, at, args.lead, args.tail, args.max_lines),
        section_frequency(entries, args.tag, args.grep, at),
    ]
    output = "\n\n".join("\n".join(p) for p in parts) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
