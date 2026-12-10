"""Run Government Bid Finder on localhost."""
import argparse
from http.server import ThreadingHTTPServer

from api.search import handler
from bidfinder.service import PUBLIC

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/states.json": ("states.json", "application/json"),
    "/favicon.png": ("favicon.png", "image/png"),
    "/desearch.png": ("desearch.png", "image/png"),
}


class LocalHandler(handler):
    def do_GET(self):
        asset = STATIC.get(self.path.split("?", 1)[0])
        if asset:
            filename, content_type = asset
            self.send_content(200, content_type, (PUBLIC / filename).read_bytes())
        else:
            self.send_content(404, "text/plain", b"Not found")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    print(f"http://127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), LocalHandler).serve_forever()
