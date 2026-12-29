"""Tests for .github/log-analyser/scripts (log_format, log_extract, log_trim, log_digest, log_context).

Run: python3 -m unittest tests/test_log_analyser.py
"""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / ".github" / "log-analyser" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import log_format as lf  # noqa: E402


def run(script, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True)


# An app log in the shape of a typical Swift logger: date, [LEVEL], [Tag], message.
LOG = "\n".join([
    "Kwikset log started, iOS 17.2, iPhone15,2, app version 4.2.0 (420), firmware version 2.1.7",
    "2026-12-16 10:00:01.100 [INFO] [BLEManager] centralManagerDidUpdateState poweredOn",
    "2026-12-16 10:10:00.000 [INFO] [LockService] connected to lock",
    "2026-12-16 10:59:40.000 [DEBUG] [LockService] sending command 0x10 token=abc123secret",
    "2026-12-16 10:59:50.250 [WARN] [BLEManager] disconnect reason=8 status=133",
    "2026-12-16 11:00:00.500 [ERROR] [LockService] command timed out for lock 3F2504E0-4F89-11D3-9A0C-0305E82C3301",
    "Stack:",
    "  0 Kwikset 0x0000000100a4b2c4 LockService.send + 120",
    "2026-12-16 11:00:00.900 [ERROR] [LockService] command timed out for lock 3F2504E0-4F89-11D3-9A0C-0305E82C3301",
    "2026-12-16 11:00:05.000 [INFO] [App] applicationDidEnterBackground",
    "2026-12-16 11:05:00.000 [ERROR] [LockService] command timed out for lock 3F2504E0-4F89-11D3-9A0C-0305E82C3301",
    "2026-12-16 11:05:01.000 [WARN] [App] reach me at dev@example.com",
]) + "\n"


class Tmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p


class Format(unittest.TestCase):
    def parse(self, line):
        return lf.parse_line(line)

    def test_timestamp_shapes(self):
        cases = {
            "2026-12-16 10:00:00.123 hi": ("2026-12-16", "10:00:00.123"),
            "2026-12-16T10:00:00.123+0530 hi": ("2026-12-16", "10:00:00.123"),
            "[2026/12/16 10:00:00,123] hi": ("2026-12-16", "10:00:00.123"),
            "2026-12-16 10:00:00.123456+0530 hi": ("2026-12-16", "10:00:00.123"),
            "12/16/2026 10:00:00 PM hi": ("2026-12-16", "22:00:00"),
            "12-16 10:00:00.123 hi": ("12-16", "10:00:00.123"),
            "Dec 16 10:00:00 hi": ("12-16", "10:00:00"),
            "Dec 16 2026 10:00:00 hi": ("2026-12-16", "10:00:00"),
            "10:00:00.123 hi": ("", "10:00:00.123"),
            "[10:00:00] hi": ("", "10:00:00"),
        }
        for line, (date, time) in cases.items():
            e = self.parse(line)
            self.assertIsNotNone(e, line)
            self.assertEqual((e["date"], e["time"]), (date, time), line)

    def test_not_a_timestamp(self):
        for line in ("Stack:", "  0 Kwikset 0x1234", "25:00:00 nope", "Amazon 10:00:00", "2026-13-40 10:00:00 x"):
            self.assertIsNone(self.parse(line), line)

    def test_levels(self):
        cases = {
            "10:00:00 [ERROR] [Tag] m": "E", "10:00:00 [warn] m": "W", "10:00:00 INFO Tag: m": "I",
            "10:00:00 E/Tag: m": "E", "10:00:00 ❌ m": "E", "10:00:00 ⚠️ m": "W", "10:00:00 [Tag] DEBUG m": "D",
            "10:00:00 [FATAL] m": "F", "10:00:00 Error: m": "E", "10:00:00 [Tag] TRACE: m": "V",
            "10:00:00 Kwikset[1:2] <Notice> m": "I",
        }
        for line, level in cases.items():
            e = self.parse(line)
            self.assertEqual(e["level"], level, line)
            self.assertFalse(e["inferred"], line)

    def test_level_inferred_from_wording_and_marked(self):
        e = self.parse("10:00:00 Request failed with status 500")
        self.assertEqual((e["level"], e["inferred"]), ("E", True))
        e = self.parse("10:00:00 Terminating app due to uncaught exception")
        self.assertEqual(e["level"], "F")
        e = self.parse("10:00:00 retrying in 5 s")
        self.assertEqual(e["level"], "W")
        e = self.parse("10:00:00 just a message")
        self.assertEqual((e["level"], e["inferred"]), ("-", True))
        self.assertEqual(lf.format_entry(e)[0], "- 10:00:00 - - -: just a message")

    def test_explicit_level_is_never_overridden_by_wording(self):
        e = self.parse("10:00:00 [INFO] [Tag] request failed, retrying")
        self.assertEqual((e["level"], e["inferred"]), ("I", False))

    def test_tags(self):
        cases = {
            "10:00:00 [INFO] [BLEManager] connected": ("BLEManager", "connected"),
            "10:00:00 INFO BLEManager: connected": ("BLEManager", "connected"),
            "10:00:00 BLEManager.swift:88 connect(): done": ("BLEManager.swift:88", "connect(): done"),
            "10:00:00 [INFO] BLEManager - connected": ("BLEManager", "connected"),
            "10:00:00 [INFO] connected to the lock": ("", "connected to the lock"),
            "10:00:00 [Tag] ERROR boom": ("Tag", "boom"),
        }
        for line, (tag, msg) in cases.items():
            e = self.parse(line)
            self.assertEqual((e["tag"], e["msg"]), (tag, msg), line)

    def test_process_and_thread_ids(self):
        e = self.parse("2026-12-16 10:00:00.123456+0530 Kwikset[1234:5678] ❌ LockService.swift:12 failed")
        self.assertEqual((e["proc"], e["pid"], e["tid"], e["level"], e["tag"]), ("Kwikset", "1234", "5678", "E", "LockService.swift:12"))
        self.assertEqual(lf.format_entry(e)[0], "2026-12-16 10:00:00.123 E 1234:5678 LockService.swift:12: failed")

    def test_continuation_lines_and_untimed_header(self):
        entries, without = lf.parse_log(["header line\n", "10:00:00 [ERROR] boom\n", "  at Foo\n", "\n", "  at Bar\n", "10:00:01 ok\n"])
        self.assertEqual(without, 3)
        self.assertEqual([e["msg"] for e in entries], ["header line", "boom", "ok"])
        self.assertIsNone(entries[0]["secs"])
        self.assertEqual(entries[1]["cont"], ["at Foo", "at Bar"])

    def test_continuation_cap(self):
        lines = ["10:00:00 boom\n"] + [f"  frame {i}\n" for i in range(lf.MAX_CONT_LINES + 7)]
        entries, _ = lf.parse_log(lines)
        self.assertEqual(len(entries[0]["cont"]), lf.MAX_CONT_LINES)
        self.assertEqual(entries[0]["cont_cut"], 7)

    def test_no_timestamps_at_all(self):
        entries, without = lf.parse_log(["one failed\n", "two\n"])
        self.assertEqual(len(entries), 2)
        self.assertTrue(all(e["secs"] is None for e in entries))

    def test_redaction(self):
        counts = lf.new_redaction_counts()
        for line, gone in [
            ('token=abc123', "abc123"), ("refresh_token: abc123", "abc123"), ('"password": "hunter2"', "hunter2"),
            ("Authorization: Bearer abc.def.ghi", "abc.def.ghi"), ("pin=1234", "1234"), ("userCode = 998877", "998877"),
            ("mail dev@example.com now", "dev@example.com"),
            ("eyJhbGciOiJI.eyJzdWIiOiIx.SflKxwRJSMeKKF2QT4", "eyJhbGciOiJI"),
        ]:
            out = lf.redact_line(line, counts)
            self.assertNotIn(gone, out, line)
        self.assertEqual(lf.redact_line("mapping=3 pinned=1 tokenCount", counts), "mapping=3 pinned=1 tokenCount")

    def test_at_parsing_and_windows(self):
        self.assertEqual(lf.parse_at("16:51"), {"date": "", "secs": 16 * 3600 + 51 * 60})
        self.assertEqual(lf.parse_at("2026-12-16 16:51:43")["date"], "2026-12-16")
        self.assertEqual(lf.parse_at("12-16T16:51:43")["date"], "12-16")
        with self.assertRaises(ValueError):
            lf.parse_at("sometime after lunch")
        e = lambda d, t: lf.parse_line(f"{d} {t} x".strip())
        at = lf.parse_at("23:59:50")
        self.assertTrue(lf.in_window(e("", "00:00:05"), at, 120, 30))  # across midnight
        at = lf.parse_at("2026-12-16 10:00:00")
        self.assertFalse(lf.in_window(e("2026-12-15", "10:00:00"), at, 120, 30))  # same time, another day
        self.assertTrue(lf.in_window(e("2026-12-16", "10:00:20"), at, 120, 30))
        self.assertTrue(lf.in_window(e("", "10:00:20"), at, 120, 30))  # no date in the log: time of day only


# The app's own logger: `TIME: TIME File.swift function(args) line: N: message`, no level, a `❗Todo--> `
# flag on unexpected states, and continuation lines. Shortened from a real QA log.
APP_LOG = "\n".join([
    " 2026-12-11 16:24:03.447: 2026-12-11 16:24:03.437 KwiksetApp.swift init() line: 158: ",
    "\tEnvironment: QA 2 Environment",
    "\tiOS: 18.7.9",
    "\tModel: iPhone XR",
    "",
    " 2026-12-11 16:24:04.437: 2026-12-11 16:24:04.436 AppDelegate.swift application(_:didFinishLaunchingWithOptions:) line: 28",
    " 2026-12-11 16:24:45.301: 2026-12-11 16:24:45.301 TokenProvider.swift primaryToken line: 33: [TokenProvider] primaryToken = Optional(\"eyJraWQiOiJtZjVNQTlyWG93.eyJzdWIiOiIwNDA4YjQ2OC0w.c2lnbmF0dXJl\")",
    " 2026-12-11 16:24:45.302: 2026-12-11 16:24:45.302 TokenProvider.swift secondaryToken line: 40: [TokenProvider] secondaryToken = nil",
    " 2026-12-11 16:24:45.303: 2026-12-11 16:24:45.303 SessionManager.swift update() line: 9: auth=loggedOut battery=ConsumerSdk.BatteryStatusType.normalOperatingState",
    " 2026-12-11 16:24:50.702: 2026-12-11 16:24:50.701 Network.swift sendAndGetResponse(_:triesLeft:) line: 138: Request failed: GET https://api.example.com/homes/x, badRequest, message: {}",
    " 2026-12-11 16:24:50.703: ❗Todo--> 2026-12-11 16:24:50.703 HomeRequester.swift fetch() line: 156: Optional(HhiCore.HttpErrorData(data: 5 bytes))",
    " 2026-12-11 16:24:50.800: 2026-12-11 16:24:50.799 Network.swift sendAndGetResponse(_:triesLeft:) line: 134: {\"data\":[{\"timeout\":3,\"errors\":[]}]}",
    " 2026-12-11 16:24:50.900: 2026-12-11 16:24:50.899 BleLockModuleImpl.swift processDiscovery(_:with:) line: 577: HA:C399 has already failed fullSync 3 times, skip fullSync",
    " 2026-12-11 16:24:51.000: 2026-12-11 16:24:50.999 AppStateProvider.swift init() line: 41: NOTI: didEnterBackground",
    " 2026-12-11 16:24:52.000: 2026-12-11 16:24:51.999 Foo.swift bar() line: 7: Password check: {\"password\":\"Test@123\",\"username\":\"me@yopmail.com\"}",
]) + "\n"


class AppLogFormat(Tmp):
    def entries(self):
        entries, without = lf.parse_log(APP_LOG.splitlines(keepends=True))
        return entries, without

    def test_double_time_file_function_line(self):
        entries, without = self.entries()
        first = entries[0]
        self.assertEqual((first["date"], first["time"]), ("2026-12-11", "16:24:03.447"))  # the first time is kept
        self.assertEqual((first["tag"], first["msg"], first["func"]), ("KwiksetApp.swift:158", "", "init()"))
        self.assertEqual(first["cont"], ["Environment: QA 2 Environment", "iOS: 18.7.9", "Model: iPhone XR"])
        self.assertEqual(lf.format_entry(first)[0], "2026-12-11 16:24:03.447 - - KwiksetApp.swift:158: init()")
        self.assertEqual(entries[1]["tag"], "AppDelegate.swift:28")
        self.assertEqual(lf.display_msg(entries[1]), "application(_:didFinishLaunchingWithOptions:)")
        self.assertEqual(without, 3)

    def test_todo_flag_and_wording_levels(self):
        by_tag = {e["tag"]: e for e in self.entries()[0]}
        self.assertEqual((by_tag["HomeRequester.swift:156"]["level"], by_tag["HomeRequester.swift:156"]["inferred"]), ("W", True))
        self.assertEqual(by_tag["Network.swift:138"]["level"], "E")  # "Request failed"
        self.assertEqual(by_tag["BleLockModuleImpl.swift:577"]["level"], "E")  # "failed fullSync"
        self.assertEqual(by_tag["Network.swift:134"]["level"], "-")  # field names inside a JSON body are not wording
        self.assertEqual(by_tag["AppStateProvider.swift:41"]["level"], "-")

    def test_redaction_keeps_state_words_and_enum_names(self):
        text = "\n".join(lf.format_entry(e)[0] for e in self.entries()[0])
        self.assertNotIn("eyJraWQ", text)
        self.assertIn("[REDACTED_JWT]", text)
        self.assertIn("secondaryToken = nil", text)  # nil is not a secret, and tells the analyser the token was missing
        self.assertIn("auth=loggedOut", text)
        self.assertIn("ConsumerSdk.BatteryStatusType.normalOperatingState", text)
        self.assertNotIn("Test@123", text)
        self.assertNotIn("yopmail", text)

    def test_pipeline_on_this_format(self):
        p = self.write("app.txt", APP_LOG)
        t = self.dir / "t.log"
        r = run("log_trim.py", str(p), "--at", "16:24:50", "--before", "10", "--after", "5", "-o", str(t))
        self.assertEqual(r.returncode, 0, r.stderr)
        d = run("log_digest.py", str(t)).stdout
        self.assertIn("| E* | Network.swift:138 | sendAndGetResponse: Request failed: GET https://api.example.com/homes/x, badRequest, message: {} | 1 |", d)
        self.assertIn("| W* | HomeRequester.swift:156 | fetch: Optional(HhiCore.HttpErrorData(data: N bytes)) | 1 |", d)
        self.assertIn("| E* | BleLockModuleImpl.swift:577 | processDiscovery: HA:CN has already failed fullSync N times, skip fullSync | 1 |", d)
        c = run("log_context.py", str(p), "--at", "16:24:50", "--tag", "Network.swift").stdout
        self.assertIn("iOS: 18.7.9", c)  # the version sits on a continuation line
        self.assertIn("Model: iPhone XR", c)
        self.assertIn("application(_:didFinishLaunchingWithOptions:)", c)
        self.assertIn("didEnterBackground", c)
        self.assertIn("Network.swift:138", c.split("## Lead-up")[1])


class Trim(Tmp):
    def trim(self, *args, log=LOG):
        p = self.write("app.log", log)
        return run("log_trim.py", str(p), *args)

    def test_window_redaction_continuations_and_header(self):
        r = self.trim("--at", "11:00:00")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# log_trim: 10 entries", r.stdout)
        self.assertIn("# log covers: 2026-12-16 10:00:01.100 .. 2026-12-16 11:05:01.000", r.stdout)
        self.assertIn("2026-12-16 10:59:50.250 W - BLEManager: disconnect reason=8 status=133", r.stdout)
        self.assertIn("    | Stack:", r.stdout)
        self.assertIn("    | 0 Kwikset 0x0000000100a4b2c4 LockService.send + 120", r.stdout)
        self.assertIn("[REDACTED_TOKEN]", r.stdout)
        self.assertNotIn("abc123secret", r.stdout)
        self.assertNotIn("10:10:00", r.stdout)  # outside the window
        self.assertNotIn("11:05:00", r.stdout)

    def test_no_at_keeps_everything_and_says_so(self):
        r = self.trim()
        self.assertIn("no --at given; time window skipped", r.stdout)
        self.assertIn("10:10:00.000 I - LockService: connected to lock", r.stdout)
        self.assertIn("reach me at [REDACTED_EMAIL]", r.stdout)

    def test_window_with_a_date(self):
        r = self.trim("--at", "2026-12-17 11:00:00")
        self.assertIn("-> 1 (window)", r.stdout)  # only the header line, which has no time to judge
        self.assertNotIn("10:59:50.250", r.stdout)  # the log has nothing on the 17th

    def test_repeats_fold(self):
        r = self.trim("--at", "11:00:00", log="\n".join([f"11:00:0{i} [ERROR] [Net] timeout" for i in range(3)] + ["11:00:04 [ERROR] [Net] other"]))
        self.assertIn("E - Net: timeout (x3)", r.stdout)

    def test_noise_tags_dropped_unless_errors(self):
        log = "11:00:00 [INFO] [Chatty] hello\n11:00:01 [ERROR] [Chatty] real problem\n11:00:02 [INFO] [App] kept\n"
        r = self.trim("--at", "11:00:00", "--extra-noise-tag", "Chatty", log=log)
        self.assertNotIn("hello", r.stdout)
        self.assertIn("real problem", r.stdout)
        self.assertIn("kept", r.stdout)

    def test_process_filter(self):
        log = ("10:00:00 Kwikset[10:1] [INFO] mine\n10:00:01 mediaserverd[99:1] [INFO] theirs\n"
               "10:00:02 Kwikset[10:1] [ERROR] boom\n  detail\n")
        r = self.trim("--process", "kwikset", log=log)
        self.assertIn("mine", r.stdout)
        self.assertIn("boom", r.stdout)
        self.assertNotIn("theirs", r.stdout)
        r = self.trim("--pid", "99", log=log)
        self.assertIn("theirs", r.stdout)
        self.assertNotIn("mine", r.stdout)
        r = self.trim("--process", "kwikset", log="10:00:00 [INFO] no ids here\n")
        self.assertIn("name no process", r.stdout)
        self.assertIn("no ids here", r.stdout)

    def test_log_with_no_timestamps_still_works(self):
        r = self.trim("--at", "11:00:00", log="connecting\nrequest failed\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no timestamps recognised", r.stdout)
        self.assertIn("E*", r.stdout)

    def test_bad_at_is_an_error(self):
        r = self.trim("--at", "lunchtime")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("can't read the time", r.stderr)

    def test_utf8_bom_is_read(self):
        p = self.dir / "bom.log"
        p.write_bytes(b"\xef\xbb\xbf10:00:00 [ERROR] boom\n")
        r = run("log_trim.py", str(p), "--at", "10:00:00")
        self.assertIn("E - -: boom", r.stdout)


class Digest(Tmp):
    def digest(self, log, *trim_args):
        p = self.write("app.log", log)
        t = self.dir / "trimmed.log"
        self.assertEqual(run("log_trim.py", str(p), *trim_args, "-o", str(t)).returncode, 0)
        r = run("log_digest.py", str(t))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_groups_by_signature_with_detail_and_inferred_levels(self):
        out = self.digest(LOG, "--at", "11:00:00", "--before", "3600", "--after", "3600")
        self.assertIn("| E | LockService | command timed out for lock UUID | 3 |", out)
        self.assertIn("| Stack: |", out)
        self.assertIn("| W | BLEManager | disconnect reason=N status=N | 1 |", out)
        self.assertNotIn("| I |", out)
        self.assertNotIn("| D |", out)

    def test_inferred_and_fatal(self):
        out = self.digest("10:00:00 Request failed\n10:00:01 [FATAL] [App] dead\n10:00:02 fine\n")
        self.assertIn("| E* | - | Request failed | 1 |", out)
        self.assertIn("| F | App | dead | 1 |", out)
        self.assertNotIn("fine", out)

    def test_empty_when_no_warnings(self):
        out = self.digest("10:00:00 [INFO] [App] fine\n")
        self.assertEqual(len(out.strip().splitlines()), 2)  # header rows only

    def test_pipes_in_messages_do_not_break_the_table(self):
        out = self.digest("10:00:00 [ERROR] [Net] a|b failed\n")
        self.assertIn("a\\|b failed", out)


class Extract(Tmp):
    def make_zip(self, entries):
        z = self.dir / "logs.zip"
        with zipfile.ZipFile(z, "w") as zf:
            for name, text in entries.items():
                zf.writestr(name, text)
        return z

    def test_text_file_copied_as_utf8(self):
        p = self.dir / "bom.log"
        p.write_bytes(b"\xef\xbb\xbf10:00:00 hi\n")
        r = run("log_extract.py", str(p), "-o", str(self.dir / "out"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.dir / "out" / "bom.log").read_bytes(), b"10:00:00 hi\n")

    def test_zip_of_several_logs_is_merged_chronologically(self):
        z = self.make_zip({
            "logs/a.txt": "2026-12-16 10:00:02.000 [INFO] second\n  continuation of second\n2026-12-16 10:00:04.000 [INFO] fourth",
            "logs/b.log": "2026-12-16 10:00:01.000 [INFO] first\n2026-12-16 10:00:03.000 [ERROR] third\n",
            "__MACOSX/logs/._a.txt": "\x00junk",
            "logs/.DS_Store": "x",
            "logs/screenshot.png": "x",
            "../evil.txt": "x",
        })
        r = run("log_extract.py", str(z), "-o", str(self.dir / "out"))
        self.assertEqual(r.returncode, 0, r.stderr)
        merged = (self.dir / "out" / "merged.txt").read_text().splitlines()
        self.assertEqual([l.split("] ", 1)[1] if "] " in l else l.strip() for l in merged],
                         ["first", "second", "continuation of second", "third", "fourth"])
        for note in ("skipped __MACOSX/logs/._a.txt: Mac metadata", "skipped logs/.DS_Store", "skipped logs/screenshot.png: not a .txt/.log",
                     "skipped ../evil.txt: unsafe path", "merged 2 files"):
            self.assertIn(note, r.stdout)

    def test_log_larger_than_the_old_200mb_cap_is_read(self):
        # 250 MB of text that compresses to a few hundred KB; the old cap refused anything over 200 MB.
        z = self.dir / "big.zip"
        line = "2026-12-16 10:00:00.000 [INFO] [App] hello\n"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf, zf.open("app.txt", "w") as f:
            chunk = (line * 100000).encode()
            for _ in range(250 * 1024 * 1024 // len(chunk) + 1):
                f.write(chunk)
        r = run("log_extract.py", str(z), "-o", str(self.dir / "out"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreater((self.dir / "out" / "merged.txt").stat().st_size, 200 * 1024 * 1024)

    def test_utf16_log_in_a_zip_is_decoded_and_ends_with_a_newline(self):
        z = self.dir / "u16.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("app.log", "10:00:00 hi".encode("utf-16"))
        r = run("log_extract.py", str(z), "-o", str(self.dir / "out"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.dir / "out" / "merged.txt").read_text(), "10:00:00 hi\n")

    def test_single_file_zip_and_unusable_inputs(self):
        z = self.make_zip({"only.txt": "10:00:00 hi"})
        r = run("log_extract.py", str(z), "-o", str(self.dir / "out"))
        self.assertEqual((self.dir / "out" / "merged.txt").read_text(), "10:00:00 hi\n")
        z = self.make_zip({"pic.png": "x"})
        self.assertNotEqual(run("log_extract.py", str(z), "-o", str(self.dir / "o2")).returncode, 0)
        p = self.write("notes.pdf", "x")
        self.assertNotEqual(run("log_extract.py", str(p), "-o", str(self.dir / "o3")).returncode, 0)

    def test_extract_then_trim_round_trip(self):
        z = self.make_zip({"a.txt": "10:00:00 [ERROR] [A] one\n", "b.txt": "10:00:01 [ERROR] [B] two\n"})
        run("log_extract.py", str(z), "-o", str(self.dir / "out"))
        r = run("log_trim.py", str(self.dir / "out" / "merged.txt"), "--at", "10:00:00")
        self.assertIn("A: one", r.stdout)
        self.assertIn("B: two", r.stdout)


class Context(Tmp):
    def context(self, *args, log=LOG):
        p = self.write("extracted.log", log)
        return run("log_context.py", str(p), *args)

    def test_sections_and_boundaries(self):
        r = self.context("--at", "11:00:00")
        self.assertEqual(r.returncode, 0, r.stderr)
        for section in ("## Log boundaries", "## Environment", "## App lifecycle", "## Lead-up and aftermath", "## How often"):
            self.assertIn(section, r.stdout)
        self.assertIn("Entries read: 9 timed, 1 with no time", r.stdout)
        self.assertIn("Line nearest the issue time: 2026-12-16 11:00:00.500 (0 s away)", r.stdout)
        self.assertIn("Gap of 2980 s between 2026-12-16 10:10:00.000 and 2026-12-16 10:59:40.000", r.stdout)
        self.assertIn("Gap of 295 s between 2026-12-16 11:00:05.000 and 2026-12-16 11:05:00.000", r.stdout)

    def test_environment_and_lifecycle_from_outside_any_window(self):
        r = self.context("--at", "11:00:00")
        self.assertIn("iOS 17.2", r.stdout)
        self.assertIn("firmware version 2.1.7", r.stdout)
        self.assertIn("centralManagerDidUpdateState poweredOn", r.stdout)
        self.assertIn("applicationDidEnterBackground", r.stdout)

    def test_leadup_by_tag_and_pattern_includes_every_level(self):
        r = self.context("--at", "11:00:00", "--tag", "BLEManager", "--grep", "sending command")
        lead = r.stdout.split("## Lead-up")[1].split("## How often")[0]
        self.assertIn("sending command 0x10 [REDACTED_TOKEN]", lead)  # a debug line, redacted
        self.assertIn("disconnect reason=8", lead)
        self.assertNotIn("connected to lock", lead)  # 10:10, outside 5 minutes
        self.assertNotIn("abc123secret", r.stdout)

    def test_default_leadup_is_every_warning_and_error(self):
        r = self.context("--at", "11:00:00")
        lead = r.stdout.split("## Lead-up")[1].split("## How often")[0]
        self.assertIn("W BLEManager: disconnect", lead)
        self.assertIn("E LockService: command timed out", lead)
        self.assertNotIn("I App: applicationDidEnterBackground", lead)

    def test_file_line_tags_match_by_file_name(self):
        log = "10:00:00 BLEManager.swift:88 connect(): peripheral disconnected\n10:00:01 BLEManager.swift:90 connect(): again\n"
        r = self.context("--at", "10:00:00", "--tag", "BLEManager.swift", log=log)
        self.assertIn("BLEManager.swift:88", r.stdout)
        self.assertIn("BLEManager.swift:90", r.stdout)
        self.assertIn("### Tag BLEManager.swift\n- 2 lines", r.stdout)

    def test_frequency_shows_chronic_versus_new(self):
        r = self.context("--at", "11:00:00", "--tag", "LockService")
        freq = r.stdout.split("## How often")[1]
        self.assertIn("2026-12-16 11:00  2", freq)
        self.assertIn("### Errors and faults", freq)

    def test_redaction_and_cap(self):
        r = self.context("--at", "11:00:00", "--max-lines", "1")
        self.assertNotIn("dev@example.com", r.stdout)
        self.assertIn("more lines not shown (the 1 nearest the issue time were kept)", r.stdout)

    def test_no_time_given_and_no_timestamps(self):
        r = self.context()
        self.assertIn("No --at given", r.stdout)
        r = self.context("--at", "11:00:00", log="connecting\nfailed\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("none with a timestamp I could read", r.stdout)

    def test_empty_input_does_not_crash(self):
        r = self.context("--at", "11:00:00", log="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("No readable log lines.", r.stdout)


if __name__ == "__main__":
    unittest.main()
