"""Local and Vercel entry point for POST /api/search."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidfinder.service import find_bids


class handler(BaseHTTPRequestHandler):
    find_bids = staticmethod(find_bids)

    def send_content(self, code, content_type, data):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/api/search":
            self.send_content(404, "text/plain", b"Not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048 or self.headers.get_content_type() != "application/json":
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise TypeError
        except (TypeError, ValueError):
            status, result = 400, {"error": "Send a JSON object with a kind of work and state."}
        else:
            status, result = self.find_bids(body.get("work"), body.get("state", ""))
        self.send_content(status, "application/json; charset=utf-8", json.dumps(result).encode())
