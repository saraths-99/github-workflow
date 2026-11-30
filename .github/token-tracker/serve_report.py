#!/usr/bin/env python3
"""Serve the Copilot workflow dashboard.

Usage:
    python3 .github/token-tracker/serve_report.py              # http://127.0.0.1:8765
    python3 .github/token-tracker/serve_report.py --port 9000 --no-browser
    python3 .github/token-tracker/serve_report.py --data-dir path/to/jsons

The data dir defaults to .logs/token-tracker/ticket_report/ in the git repo it's run from, where
token_tracker.py writes one <ticket ID>_<run>.json per ticket run. Point --data-dir at another
folder to see files gathered from several machines. Listens on 127.0.0.1 only.

Routes:
    /          -> Report.html
    /api/runs  -> every *.json in the data dir as [{file, data} | {file, error}]
                  (a broken file is reported, never fatal)
"""
import argparse
import json
import subprocess
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "Report.html"


def default_data_dir():
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
        repo = Path(out.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        repo = Path.cwd()
    return repo / ".logs" / "token-tracker" / "ticket_report"


def make_handler(data_dir: Path):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html", "/Report.html"):
                try:
                    return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                except OSError as e:
                    return self._send(500, str(e).encode(), "text/plain")
            if path == "/api/runs":
                out = []
                for f in sorted(data_dir.glob("*.json")):
                    try:
                        out.append({"file": f.name, "data": json.loads(f.read_text(encoding="utf-8"))})
                    except Exception as e:  # broken file: report it, keep going
                        out.append({"file": f.name, "error": f"{type(e).__name__}: {e}"})
                return self._send(200, json.dumps(out).encode(), "application/json")
            self._send(404, b"not found", "text/plain")

        def log_message(self, fmt, *args):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--data-dir", help="folder of <ticket ID>_<run>.json files (default: this repo's "
                    ".logs/token-tracker/ticket_report/)")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    data_dir = Path(a.data_dir).resolve() if a.data_dir else default_data_dir()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(data_dir))
    url = f"http://127.0.0.1:{a.port}/"
    print(f"Dashboard: {url}  (reading {data_dir})  Ctrl+C to stop")
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
