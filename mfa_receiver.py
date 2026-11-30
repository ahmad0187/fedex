#!/usr/bin/env python3
"""Tiny receiver for the FedEx/PurpleID SMS verification code.

The iPhone Shortcut ("When I get a message containing PurpleID" -> Get Contents of URL)
POSTs the text here. We pull the 6-digit code out and save it to mfa_code.json, which
fedex_monitor.py reads when Okta asks for a code. Runs as its own systemd service so it
can never affect the monitor. Standard library only.

  POST /sms        header  X-Token: <MFA_SMS_TOKEN>    body: the SMS text (or {"text": "..."})
  POST /code       same, but the body is just the code (manual fallback, e.g. curl)
  GET  /health     -> ok

Env (from /root/fedex/.env): MFA_SMS_TOKEN (required), MFA_SMS_PORT (default 8765).
"""
import hmac
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_PATH = HERE / "mfa_code.json"
TOKEN = os.environ.get("MFA_SMS_TOKEN", "")
PORT = int(os.environ.get("MFA_SMS_PORT", "8765"))


class Handler(BaseHTTPRequestHandler):
    def _reply(self, status: int, text: str) -> None:
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(200, "ok") if self.path == "/health" else self._reply(404, "not found")

    def do_POST(self):
        supplied = self.headers.get("X-Token", "")
        if not TOKEN or not hmac.compare_digest(supplied, TOKEN):
            return self._reply(403, "forbidden")
        try:
            n = min(int(self.headers.get("Content-Length", "0")), 4096)
            raw = self.rfile.read(n).decode("utf-8", "replace")
        except Exception:
            return self._reply(400, "bad request")
        try:
            raw = json.loads(raw).get("text", raw)  # Shortcuts may send JSON
        except Exception:
            pass
        m = re.search(r"(?<!\d)(\d{6})(?!\d)", str(raw))
        if not m:
            return self._reply(422, "no 6-digit code found")
        CODE_PATH.write_text(json.dumps({"code": m.group(1), "ts": time.time()}))
        os.chmod(CODE_PATH, 0o600)
        print(f"{time.strftime('%H:%M:%S')} code received", flush=True)  # never log the code itself
        self._reply(200, "ok")

    def log_message(self, *a):  # keep the journal quiet
        pass


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("MFA_SMS_TOKEN is not set in .env -- refusing to start an open endpoint.")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
