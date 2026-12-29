"""Shared reading of a plain-text app log, for the log-analyser scripts. Plain Python 3, no AI, no network.

An iOS app's log is an ordinary text file: one line per message, usually starting with a timestamp,
often (not always) with a level and a tag, and sometimes followed by lines with no timestamp of their
own (a stack trace, a dumped object). This module reads that without being told the exact format.

Timestamps recognised at the start of a line, optionally in [ ] ( ) or < >, with a time zone offset,
AM/PM or a fraction of a second (the zone is ignored: times are compared as written in the log):
    2026-12-16 10:00:00.123     2026-12-16T10:00:00.123+0530     2026/12/16 10:00:00,123
    12/16/2026 10:00:00         (month first)
    12-16 10:00:00.123          Dec 16 10:00:00      Dec 16 2026 10:00:00
    10:00:00.123                (time only)
After it, in any of the usual orders and each optional:
    Process[pid:tid]    LEVEL (ERROR, [WARN], W/, an emoji ...)    [Tag] / File.swift:12 / Tag:
The app's own logger writes `TIME: TIME File.swift function(args) line: 12: message` (the second time,
when the message was made, is dropped; the file and line become the tag `File.swift:12` and the function
name starts the message), with `❗Todo--> ` after the first time on the lines it flags as unexpected.
A line with no recognised timestamp belongs to the line before it. A line with no level gets one
inferred from its wording (error, failed, timed out ...) and marked with a `*`; when it has none of
that wording either, its level is `-`. Levels are V D I W E F: verbose, debug, info, warning, error,
fault or fatal.
"""
import re
from datetime import date as _date

MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}

_TIME = (
    r"(?P<h>\d{1,2}):(?P<mi>\d{2}):(?P<s>\d{2})(?:[.,:](?P<f>\d{1,9}))?"
    r"(?:\s?(?P<ap>[AaPp]\.?[Mm]\.?)(?![A-Za-z]))?"
    r"(?:Z|[+-]\d{2}(?::?\d{2})?)?(?:\s(?:UTC|GMT)\b)?"
)
_OPEN = r"^\s*[\[(<]?"
TIMESTAMP_RES = [
    re.compile(_OPEN + r"(?P<y>\d{4})[-/.](?P<mo>\d{1,2})[-/.](?P<d>\d{1,2})(?:T|_|\s+)" + _TIME),
    re.compile(_OPEN + r"(?P<mo>\d{1,2})/(?P<d>\d{1,2})/(?P<y>\d{4}),?\s+" + _TIME),
    re.compile(_OPEN + r"(?P<mo>\d{2})-(?P<d>\d{2})(?:T|\s+)" + _TIME),
    re.compile(
        _OPEN + r"(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+)?"
        r"(?P<mon>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?P<d>\d{1,2})"
        r"(?:,?\s+(?P<y>\d{4}))?,?\s+" + _TIME
    ),
    re.compile(_OPEN + _TIME),
]
_CLOSE_RE = re.compile(r"^[\])>]")


def parse_timestamp(text):
    """The timestamp at the start of `text`, or None. date is 'YYYY-MM-DD', 'MM-DD' or ''."""
    for pattern in TIMESTAMP_RES:
        m = pattern.match(text)
        if not m:
            continue
        g = m.groupdict()
        h, mi, s = int(g["h"]), int(g["mi"]), int(g["s"])
        ap = (g.get("ap") or "").lower()
        if ap:
            if not 1 <= h <= 12:
                continue
            h = h % 12 + (12 if ap.startswith("p") else 0)
        if h > 23 or mi > 59 or s > 60:
            continue
        month = MONTHS[g["mon"].lower()] if g.get("mon") else (int(g["mo"]) if g.get("mo") else None)
        day = int(g["d"]) if g.get("d") else None
        year = int(g["y"]) if g.get("y") else None
        if month is not None:
            if not (1 <= month <= 12 and 1 <= (day or 0) <= 31):
                continue
            date = f"{year:04d}-{month:02d}-{day:02d}" if year else f"{month:02d}-{day:02d}"
        else:
            date = ""
        frac = g.get("f") or ""
        end = m.end()
        close = _CLOSE_RE.match(text[end:])
        if close:
            end += 1
        return {
            "date": date,
            "time": f"{h:02d}:{mi:02d}:{s:02d}" + (f".{frac[:3].ljust(3, '0')}" if frac else ""),
            "sortable": f"{h:02d}:{mi:02d}:{s:02d}.{frac[:6].ljust(6, '0')}",
            "secs": h * 3600 + mi * 60 + s,
            "end": end,
        }
    return None


def sort_key(line):
    """A string that sorts lines chronologically, or None for a line with no timestamp of its own."""
    ts = parse_timestamp(line)
    return f"{ts['date']} {ts['sortable']}" if ts else None


# ---- redaction ---------------------------------------------------------------------------------

JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]*")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
TOKEN_KV_RE = re.compile(
    r"(?i)\b(?:[\w-]*?(?:token|secret|password|passcode|passwd)|authorization|auth[_-]?(?:key|header)|bearer|"
    r"api[_-]?key|pin(?:code)?|user[_-]?code)[\"']?\s*[=:]\s*(?:Optional\()?[\"']?(?:bearer\s+)?"
    r"(?!(?:nil|null|none|true|false|undefined|<nil>)\b|\[REDACTED_)[^\s\"',;)]+"
)
REDACT_LABELS = ("JWT", "EMAIL", "TOKEN")


def new_redaction_counts():
    return {label: 0 for label in REDACT_LABELS}


def redact_line(line, counts):
    def _sub(pattern, label, text):
        def repl(m):
            counts[label] += 1
            return f"[REDACTED_{label}]"

        return pattern.sub(repl, text)

    line = _sub(JWT_RE, "JWT", line)
    line = _sub(EMAIL_RE, "EMAIL", line)
    return _sub(TOKEN_KV_RE, "TOKEN", line)


# ---- level, process and tag --------------------------------------------------------------------

LEVEL_WORDS = {
    "VERBOSE": "V", "VERB": "V", "TRACE": "V",
    "DEBUG": "D", "DBG": "D",
    "INFO": "I", "INFORMATION": "I", "NOTICE": "I", "DEFAULT": "I",
    "WARN": "W", "WARNING": "W",
    "ERROR": "E", "ERR": "E", "SEVERE": "E",
    "FAULT": "F", "CRITICAL": "F", "FATAL": "F", "ALERT": "F", "EMERGENCY": "F", "EMERG": "F",
}
_WORDS = "|".join(sorted(LEVEL_WORDS, key=len, reverse=True))
BRACKET_LEVEL_RE = re.compile(rf"[\[(<]\s*(?P<lv>{_WORDS}|[VDIWEF])\s*[\])>]", re.I)
BARE_UPPER_RE = re.compile(rf"^(?P<lv>{_WORDS})\b[\s:|/-]*")
BARE_COLON_RE = re.compile(rf"^(?P<lv>{_WORDS})\s*:\s*", re.I)
LOOSE_UPPER_RE = re.compile(rf"(?<![\w.])(?P<lv>{_WORDS})(?![\w.])\s*:?")
SLASH_RE = re.compile(r"^(?P<lv>[VDIWEF])/")
EMOJI_LEVELS = {
    "❌": "E", "🛑": "E", "⛔": "E", "🔴": "E", "🚨": "E", "💥": "F",
    "⚠️": "W", "⚠": "W", "❗": "W", "❕": "W", "🟡": "W", "🟠": "W",
    "ℹ️": "I", "ℹ": "I", "🔵": "I", "🟢": "I", "✅": "I", "🐛": "D", "🔍": "D",
}
PROC_RE = re.compile(r"^(?P<proc>[^\s\[\]:]+)\[(?P<pid>\d+)(?::(?P<tid>\w+))?\]:?\s*")
_LEAD_SEP = re.compile(r"^[\s|,;:–-]+")

INFER_F = re.compile(
    r"(?i)\b(fatal error|fatalerror|terminating app due to|uncaught exception|EXC_[A-Z_]+|"
    r"SIG(?:ABRT|SEGV|BUS|ILL|TRAP|KILL)|crash(?:ed)?|0x8badf00d)\b"
)
INFER_E = re.compile(
    r"(?i)\b(errors?|exception|failed|failure|fails|unable to|cannot|can't|couldn't|could not|"
    r"assert(?:ion)?|unauthori[sz]ed|not authori[sz]ed)\b"
)
INFER_W = re.compile(
    r"(?i)\b(warn(?:ing)?|time[ds]? ?out|timeout|retry(?:ing)?|denied|refused|invalid|unexpected|"
    r"lost connection)\b"
)

SWIFT_LOC_RE = re.compile(
    r"^(?P<file>[\w+.-]+\.(?:swift|mm|m|h|cpp|c))\s+(?P<func>.*?)\s*line:\s*(?P<ln>\d+):?\s*(?P<msg>.*)$"
)
FLAG_RE = re.compile(r"^(?P<flag>\S{1,30}?-->)\s*")
BRACKET_TAG_RE = re.compile(r"^\[(?P<t>[^\]\s][^\]]{0,60})\]\s*")
ANGLE_TAG_RE = re.compile(r"^<(?P<t>[A-Za-z_][\w.]{0,60})>\s*")
FILE_TAG_RE = re.compile(r"^(?P<t>[\w+.-]+\.(?:swift|mm|m|h|cpp|c))(?P<ln>:\d+)?(?::\d+)?[\s:|-]*")
COLON_TAG_RE = re.compile(r"^(?P<t>[A-Za-z_][\w.+-]{0,60}):\s+")
DASH_TAG_RE = re.compile(r"^(?P<t>[A-Z][A-Za-z0-9_]{2,60}(?:\.[A-Za-z_]\w*)?)\s+[-–|]\s+")


def _take_level(rest):
    """(level or None, rest without the level token)."""
    for emoji, level in EMOJI_LEVELS.items():
        if rest.startswith(emoji):
            return level, rest[len(emoji):].lstrip(" \t:|-")
    m = SLASH_RE.match(rest)
    if m:
        return m.group("lv"), rest[m.end():]
    for pattern in (BARE_UPPER_RE, BARE_COLON_RE):
        m = pattern.match(rest)
        if m:
            return LEVEL_WORDS[m.group("lv").upper()], rest[m.end():]
    for m in BRACKET_LEVEL_RE.finditer(rest[:80]):
        lv = m.group("lv")
        if len(lv) == 1 and not lv.isupper():
            continue
        level = lv.upper() if len(lv) == 1 else LEVEL_WORDS[lv.upper()]
        return level, (rest[:m.start()] + " " + rest[m.end():]).lstrip(" \t:|-")
    m = LOOSE_UPPER_RE.search(rest[:60])
    if m:
        return LEVEL_WORDS[m.group("lv")], (rest[:m.start()] + " " + rest[m.end():]).lstrip(" \t:|-")
    return None, rest


def _take_tag(rest):
    """(tag, message, function name). The function is only known for `File.swift func line: N: msg`."""
    rest = rest.lstrip()
    m = SWIFT_LOC_RE.match(rest)
    if m:
        return f"{m.group('file')}:{m.group('ln')}", m.group("msg"), m.group("func").strip()
    for pattern in (BRACKET_TAG_RE, ANGLE_TAG_RE, FILE_TAG_RE, COLON_TAG_RE, DASH_TAG_RE):
        m = pattern.match(rest)
        if m:
            tag = m.group("t") + (m.groupdict().get("ln") or "")
            return tag, rest[m.end():], ""
    return "", rest, ""


def infer_level(msg):
    msg = msg.split("{", 1)[0]  # the wording before a JSON body, not the field names inside it
    if INFER_F.search(msg):
        return "F"
    if INFER_E.search(msg):
        return "E"
    if INFER_W.search(msg):
        return "W"
    return "-"


def untimed_entry(line):
    msg = line.strip()
    return {"date": "", "time": "", "secs": None, "sortable": "", "proc": "", "pid": "", "tid": "",
            "level": infer_level(msg), "inferred": True, "tag": "", "msg": msg, "func": "", "cont": [], "cont_cut": 0}


def parse_line(line):
    """One log entry from a line that starts with a timestamp; None for any other line."""
    ts = parse_timestamp(line)
    if not ts:
        return None
    rest = _LEAD_SEP.sub("", line[ts["end"]:])
    rest, flagged = _drop_second_time(rest, ts)
    proc = pid = tid = ""
    m = PROC_RE.match(rest)
    if m:
        proc, pid, tid = m.group("proc"), m.group("pid"), m.group("tid") or ""
        rest = rest[m.end():]
    level, rest = _take_level(rest)
    tag, msg, func = _take_tag(rest)
    msg = msg.strip()
    inferred = level is None or flagged
    if level is None:
        level = infer_level(msg)
    if flagged and level in ("-", "I", "D", "V"):
        level = "W"
    return {"date": ts["date"], "time": ts["time"], "secs": ts["secs"], "sortable": ts["sortable"],
            "proc": proc, "pid": pid, "tid": tid, "level": level, "inferred": inferred,
            "tag": tag, "msg": msg, "func": func, "cont": [], "cont_cut": 0}


def _drop_second_time(rest, ts):
    """Some loggers write the time twice (`TIME: TIME message`), after an optional flag such as
    `❗Todo--> `. Drops the second time when it is within a minute of the first. Returns (rest, flagged)."""
    flag = FLAG_RE.match(rest)
    body = rest[flag.end():] if flag else rest
    second = parse_timestamp(body)
    if second and second["secs"] is not None and abs(delta(ts["date"], ts["secs"], second["date"], second["secs"])) <= 60:
        return _LEAD_SEP.sub("", body[second["end"]:]), bool(flag)
    return rest, False


MAX_CONT_LINES = 25
MAX_CONT_CHARS = 400


def iter_log(raw_lines, counts=None, skipped=None):
    """Redact, then yield every entry in file order, one at a time (so a huge log is never held whole).

    A line with no timestamp is attached to the entry before it (a stack trace, a dumped object).
    Lines before the first timestamp, or all lines when the log has none, are separate entries with
    no time. `skipped`, if given, is a dict whose "without" is raised by each line that carried no
    timestamp of its own."""
    counts = counts if counts is not None else new_redaction_counts()
    pending = None
    for raw in raw_lines:
        line = redact_line(raw.rstrip("\r\n"), counts)
        if not line.strip():
            continue
        entry = parse_line(line)
        if entry:
            if pending is not None:
                yield pending
            pending = entry
            continue
        if skipped is not None:
            skipped["without"] += 1
        if pending is None or pending["secs"] is None:
            if pending is not None:
                yield pending
            pending = untimed_entry(line)
        elif len(pending["cont"]) < MAX_CONT_LINES:
            pending["cont"].append(line.strip()[:MAX_CONT_CHARS])
        else:
            pending["cont_cut"] += 1
    if pending is not None:
        yield pending


def parse_log(raw_lines, counts=None):
    """iter_log, all at once: returns (entries, without_timestamp) where the second value is how many
    lines carried no timestamp of their own."""
    skipped = {"without": 0}
    entries = list(iter_log(raw_lines, counts, skipped))
    return entries, skipped["without"]


# ---- time arithmetic ---------------------------------------------------------------------------

def parse_at(value):
    """The issue time: 'HH:MM[:SS]', optionally after a date ('2026-12-16 ', '12-16 ' ...)."""
    text = value.strip()
    if re.fullmatch(r"\d{1,2}:\d{2}", text) or re.search(r"[ T]\d{1,2}:\d{2}$", text):
        text += ":00"
    ts = parse_timestamp(text)
    if not ts or ts["end"] < len(text.rstrip("])> ")):
        raise ValueError(f"can't read the time '{value}' (use HH:MM:SS, or 'YYYY-MM-DD HH:MM:SS')")
    return {"date": ts["date"], "secs": ts["secs"]}


def _day(date, other_has_year):
    """A day number for a date, or None. A date without a year is placed in a leap year."""
    try:
        if len(date) == 10 and other_has_year:
            y, mo, d = (int(x) for x in date.split("-"))
            return _date(y, mo, d).toordinal()
        mo, d = (int(x) for x in date[-5:].split("-"))
        return _date(2000, mo, d).toordinal()
    except ValueError:
        return None


def delta(a_date, a_secs, b_date, b_secs):
    """Seconds from point a to point b: by date and time when both carry a date, else by time of
    day alone, taken the short way round midnight."""
    if a_date and b_date:
        both_years = len(a_date) == 10 and len(b_date) == 10
        da, db = _day(a_date, both_years), _day(b_date, both_years)
        if da is not None and db is not None:
            return (db - da) * 86400 + b_secs - a_secs
    d = b_secs - a_secs
    return min((d, d - 86400, d + 86400), key=abs)


def offset(entry, at):
    """Seconds from the issue time to the entry (negative = before). None if the entry has no time."""
    if entry["secs"] is None:
        return None
    return delta(at["date"], at["secs"], entry["date"], entry["secs"])


def in_window(entry, at, before, after):
    if at is None:
        return True
    d = offset(entry, at)
    return True if d is None else -before <= d <= after


def distance(entry, at):
    d = None if at is None else offset(entry, at)
    return 0 if d is None else abs(d)


# ---- output ------------------------------------------------------------------------------------

def display_msg(e):
    """The message as shown: a logger's function name leads it (`fullSync: failed ...`); with no
    message left, the function with its argument labels is the message."""
    func = e.get("func", "")
    base = func.split("(")[0].strip()
    if not base:
        return e["msg"]
    return f"{base}: {e['msg']}" if e["msg"] else func


def search_text(e, with_continuation=False):
    """Everything a pattern should be tried on: tag, full function name, message (and continuation lines)."""
    parts = [f"{e['tag']}:", e.get("func", ""), e["msg"]]
    if with_continuation:
        parts += e["cont"]
    return " ".join(p for p in parts if p)


def format_entry(e):
    """One trimmed-log line, plus an indented line for each continuation line."""
    ids = f"{e['pid']}:{e['tid']}" if e["pid"] and e["tid"] else (e["pid"] or "-")
    level = e["level"] + ("*" if e["inferred"] and e["level"] != "-" else "")
    suffix = f" (x{e['count']})" if e.get("count", 1) > 1 else ""
    out = [f"{e['date'] or '-'} {e['time'] or '-'} {level} {ids} {e['tag'] or '-'}: {display_msg(e)}{suffix}"]
    out += [f"    | {c}" for c in e["cont"]]
    if e["cont_cut"]:
        out.append(f"    | ... {e['cont_cut']} more lines")
    return out


def fold_repeats(entries):
    """Collapse consecutive identical entries into one with a count."""
    folded = []
    for entry in entries:
        sig = (entry["level"], entry["tag"], entry.get("func", ""), entry["msg"], tuple(entry["cont"]))
        if folded and folded[-1]["_sig"] == sig:
            folded[-1]["count"] += 1
            continue
        entry["_sig"] = sig
        entry["count"] = 1
        folded.append(entry)
    return folded
