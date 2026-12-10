"""Local static web server with HTTP Range (206 Partial Content) support for video seeking."""

from __future__ import annotations

import argparse
import mimetypes
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


class RangeStaticHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        rel_path = urllib.parse.unquote(parsed.path).lstrip("/")
        if not rel_path:
            rel_path = "index.html"

        target = (ROOT_DIR / rel_path).resolve()
        if not target.is_relative_to(ROOT_DIR) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        mime_type, _ = mimetypes.guess_type(str(target))
        if target.suffix.lower() in (".js", ".mjs"):
            mime_type = "application/javascript; charset=utf-8"
        mime_type = mime_type or "application/octet-stream"

        file_size = target.stat().st_size
        range_header = self.headers.get("Range")

        if range_header and range_header.startswith("bytes="):
            spec = range_header.replace("bytes=", "", 1).split(",")[0].strip()
            start_str, _, end_str = spec.partition("-")
            try:
                start = int(start_str) if start_str else 0
                end = int(end_str) if end_str else file_size - 1
            except ValueError:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return

            end = min(end, file_size - 1)
            if start < 0 or start > end:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return

            chunk_len = end - start + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", mime_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(chunk_len))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()

            with target.open("rb") as handle:
                handle.seek(start)
                remaining = chunk_len
                while remaining > 0:
                    buf = handle.read(min(65536, remaining))
                    if not buf:
                        break
                    self.wfile.write(buf)
                    remaining -= len(buf)
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(file_size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

        with target.open("rb") as handle:
            while True:
                buf = handle.read(65536)
                if not buf:
                    break
                self.wfile.write(buf)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Una cosita llamada amor locally")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), RangeStaticHandler)
    print(f"Netflix local disponible en http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
