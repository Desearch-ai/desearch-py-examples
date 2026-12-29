"""Verify the Desearch-Signature header of a monitor webhook delivery.

    python verify_webhook.py check   # sign a sample body, accept it, reject a changed copy
    python verify_webhook.py serve   # receive deliveries on http://127.0.0.1:8000/

`serve` needs DESEARCH_WEBHOOK_SECRET: the monitor's webhook_secret. Standard library only.
"""

import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

TOLERANCE_SECONDS = 300  # reject a timestamp more than 5 minutes away from now


def verify(secret: str, header: str, body: bytes) -> bool:
    """True when `header` signs these exact body bytes with `secret`, within 5 minutes."""
    try:
        parts = dict(part.strip().split("=", 1) for part in header.split(","))
        timestamp, received = parts["t"], parts["v1"]
        if abs(time.time() - int(timestamp)) > TOLERANCE_SECONDS:
            return False
    except (KeyError, ValueError):
        return False
    signed = timestamp.encode() + b"." + body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), received.encode())


def sign(secret: str, timestamp: int, body: bytes) -> str:
    """The header Desearch sends: t=<unix seconds>,v1=<hex HMAC-SHA256 of "<t>.<body>">."""
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def check() -> bool:
    """Accept a signed sample delivery, reject a copy with one changed byte."""
    secret = "whsec_" + secrets.token_urlsafe(32)  # throwaway, never printed
    body = json.dumps({"id": "sample", "type": "monitor.test", "created_at": "2026-12-29T00:00:00Z"}).encode()
    header = sign(secret, int(time.time()), body)
    changed = body.replace(b"monitor.test", b"monitor.tesT")
    accepted, rejected = verify(secret, header, body), not verify(secret, header, changed)
    print(f"signed delivery accepted: {accepted}")
    print(f"changed copy rejected:    {rejected}")
    return accepted and rejected


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))  # the raw bytes, before any JSON parsing
        if not verify(os.environ["DESEARCH_WEBHOOK_SECRET"], self.headers.get("Desearch-Signature", ""), body):
            self.send_response(401)
            self.end_headers()
            print("rejected: signature does not match", flush=True)
            return
        event = json.loads(body)
        self.send_response(200)
        self.end_headers()
        print(f"accepted: {event['type']} delivery {self.headers.get('Desearch-Delivery')}", flush=True)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    if command == "check":
        sys.exit(0 if check() else 1)
    if command == "serve":
        if not os.environ.get("DESEARCH_WEBHOOK_SECRET"):
            sys.exit("Set DESEARCH_WEBHOOK_SECRET to the monitor's webhook_secret first.")
        print("Listening on http://127.0.0.1:8000/", flush=True)
        HTTPServer(("127.0.0.1", 8000), Receiver).serve_forever()
    sys.exit(f"Unknown command {command!r}: use check or serve.")
