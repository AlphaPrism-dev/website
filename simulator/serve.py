"""Local host for a standalone checkout."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "dist"
PREFIX = "/AlphaPrism/"
URL = "http://127.0.0.1:8743" + PREFIX


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith(PREFIX):
            return self.send_error(404)
        asset = (ROOT / (path[len(PREFIX) :] or "index.html")).resolve()
        if not asset.is_relative_to(ROOT) or not asset.is_file():
            return self.send_error(404)
        data = asset.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", guess_type(asset.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_HEAD = do_GET


if __name__ == "__main__":
    if not (ROOT / "index.html").exists():
        raise SystemExit("Run python build.py first.")
    with ThreadingHTTPServer(("127.0.0.1", 8743), Handler) as server:
        print(URL, flush=True)
        server.serve_forever()
