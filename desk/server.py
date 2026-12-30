"""The Approval Desk web server. Python's built-in server only, nothing to install.

Run from the repository folder:  python -m desk.server
Then open http://127.0.0.1:8765 in your browser.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from desk.core import Desk

PAGE = Path(__file__).parent / "index.html"
ACCOUNTS = ["halvorsen-freight", "nordvik-cold", "castellan-parts"]
desk = Desk(wait_seconds=120)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        if self.path == "/":
            if PAGE.exists():
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            else:
                self._send(200, b"Approval Desk API is running. The page comes in step 3.", "text/plain")
        elif self.path == "/api/state":
            self._send(200, {**desk.snapshot(), "accounts": ACCOUNTS})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = self._json_body()
            if self.path == "/api/ask":
                customer = body.get("customer_id") or None
                if customer not in [None, *ACCOUNTS]:
                    return self._send(400, {"error": "unknown customer"})
                self._send(200, {"job": desk.submit(str(body.get("message", "")), customer)})
            elif self.path == "/api/decide":
                ok = desk.decide(int(body["card"]), bool(body["approve"]))
                self._send(200 if ok else 409, {"ok": ok})
            else:
                self._send(404, {"error": "not found"})
        except (ValueError, KeyError, TypeError):
            self._send(400, {"error": "bad request"})

    def log_message(self, *args):
        pass  # keep the console quiet


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Approval Desk running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
