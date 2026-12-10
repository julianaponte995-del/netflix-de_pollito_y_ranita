"""Local visual media curator server for Google Takeout photos and videos."""

from __future__ import annotations

import argparse
import datetime
import json
import mimetypes
import os
import re
import tempfile
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

YEARS = ["2022", "2023", "2024", "2025", "2026"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".3gp"}
APRIL_2022_TS = int(datetime.datetime(2022, 4, 1, 0, 0, 0).timestamp())
CLUTTER_RE = re.compile(r"^(screenshot|captura|fb_img_|screen_recording)", re.IGNORECASE)

DEFAULT_SELECTION = {
    "heroImage": None,
    "thumbnails": {},
    "episodes": {year: [] for year in YEARS},
}


def discover_photos_root(takeout_dir: Path) -> Path:
    """Find the Google Fotos directory even when its name has a non-breaking space."""
    if not takeout_dir.exists():
        raise FileNotFoundError(f"Takeout directory not found: {takeout_dir}")

    for child in takeout_dir.iterdir():
        if child.is_dir() and any(
            (child / f"Fotos del {year}").is_dir() for year in YEARS
        ):
            return child

    if any((takeout_dir / f"Fotos del {year}").is_dir() for year in YEARS):
        return takeout_dir

    raise FileNotFoundError(f"Could not find 'Fotos del 202*' folders inside {takeout_dir}")


def read_sidecar_timestamp(folder: Path, filename: str, file_path: Path) -> int:
    """Read photoTakenTime.timestamp from Google Takeout sidecar JSON, else mtime."""
    candidates = [
        folder / f"{filename}.supplemental-metadata.json",
        folder / f"{filename}.json",
    ]
    stem = Path(filename).stem
    for candidate in candidates:
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                ts = data.get("photoTakenTime", {}).get("timestamp")
                if ts is not None:
                    return int(ts)
            except (OSError, ValueError, TypeError):
                pass

    # Fallback: check truncated sidecar names if any
    prefix = filename[:35]
    if prefix:
        for entry in folder.iterdir():
            if (
                entry.name.startswith(prefix)
                and entry.suffix.lower() == ".json"
                and stem[:12] in entry.name
            ):
                try:
                    data = json.loads(entry.read_text(encoding="utf-8"))
                    ts = data.get("photoTakenTime", {}).get("timestamp")
                    if ts is not None:
                        return int(ts)
                except (OSError, ValueError, TypeError):
                    pass

    return int(file_path.stat().st_mtime)


def build_index(photos_root: Path) -> dict:
    """Index all supported photos/videos per year, filtering 2022 from April onward."""
    years_data: dict[str, list[dict]] = {}
    stats: dict[str, dict] = {}

    for year in YEARS:
        folder = photos_root / f"Fotos del {year}"
        items: list[dict] = []
        excluded_before_april = 0

        if folder.is_dir():
            for entry in folder.iterdir():
                if not entry.is_file():
                    continue
                ext = entry.suffix.lower()
                if ext in IMAGE_EXTS:
                    kind = "image"
                elif ext in VIDEO_EXTS:
                    kind = "video"
                else:
                    continue

                ts = read_sidecar_timestamp(folder, entry.name, entry)
                if year == "2022" and ts < APRIL_2022_TS:
                    excluded_before_april += 1
                    continue

                dt = datetime.datetime.fromtimestamp(ts)
                encoded_name = urllib.parse.quote(entry.name)
                items.append(
                    {
                        "id": f"{year}/{entry.name}",
                        "year": year,
                        "filename": entry.name,
                        "kind": kind,
                        "timestamp": ts,
                        "dateLabel": dt.strftime("%Y-%m-%d %H:%M"),
                        "hidden": bool(CLUTTER_RE.match(entry.name)),
                        "url": f"/media/{year}/{encoded_name}",
                    }
                )

        items.sort(key=lambda item: (item["timestamp"], item["filename"]))
        years_data[year] = items
        stats[year] = {
            "total": len(items),
            "images": sum(1 for item in items if item["kind"] == "image"),
            "videos": sum(1 for item in items if item["kind"] == "video"),
            "hidden": sum(1 for item in items if item["hidden"]),
            "excludedBeforeApril2022": excluded_before_april,
        }

    return {"years": YEARS, "stats": stats, "itemsByYear": years_data}


def load_selection(output_path: Path) -> dict:
    """Load saved selection JSON or return defaults."""
    if output_path.is_file():
        try:
            data = json.loads(output_path.read_text(encoding="utf-8"))
            merged = {
                "heroImage": data.get("heroImage"),
                "thumbnails": dict(data.get("thumbnails") or {}),
                "episodes": {
                    year: list((data.get("episodes") or {}).get(year, []))
                    for year in YEARS
                },
            }
            return merged
        except (OSError, ValueError, TypeError):
            pass
    return {
        "heroImage": None,
        "thumbnails": {},
        "episodes": {year: [] for year in YEARS},
    }


def save_selection_atomic(output_path: Path, payload: dict) -> dict:
    """Validate and atomically persist selection JSON."""
    clean = {
        "heroImage": payload.get("heroImage"),
        "thumbnails": {
            str(k): v for k, v in (payload.get("thumbnails") or {}).items() if k in YEARS and v
        },
        "episodes": {
            year: list(dict.fromkeys((payload.get("episodes") or {}).get(year, [])))
            for year in YEARS
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(output_path.parent), prefix=".curator-", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(clean, handle, indent=2, ensure_ascii=False)
        os.replace(tmp_name, output_path)
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
    return clean


def make_handler(
    html_path: Path,
    photos_root: Path,
    output_path: Path,
    index_payload: dict,
):
    index_bytes = json.dumps(index_payload, ensure_ascii=False).encode("utf-8")

    class CuratorHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            # Keep console output clean during media grid browsing
            return

        def send_json(self, data: bytes | dict, status: int = HTTPStatus.OK) -> None:
            body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                body = html_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/index":
                self.send_json(index_bytes)
                return

            if path == "/api/selection":
                self.send_json(load_selection(output_path))
                return

            if path.startswith("/media/"):
                self.serve_media(path)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/selection":
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return

            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
                saved = save_selection_atomic(output_path, payload)
                self.send_json(saved)
            except (ValueError, TypeError) as exc:
                self.send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)

        def serve_media(self, path: str) -> None:
            parts = path.split("/", 3)
            if len(parts) != 4:
                self.send_error(HTTPStatus.BAD_REQUEST, "Invalid media path")
                return

            year = parts[2]
            filename = urllib.parse.unquote(parts[3])
            if year not in YEARS:
                self.send_error(HTTPStatus.NOT_FOUND, "Invalid year")
                return

            year_dir = (photos_root / f"Fotos del {year}").resolve()
            target = (year_dir / filename).resolve()
            if target.parent != year_dir or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Media file not found")
                return

            mime_type, _ = mimetypes.guess_type(str(target))
            mime_type = mime_type or "application/octet-stream"
            file_size = target.stat().st_size
            range_header = self.headers.get("Range")

            if range_header and range_header.startswith("bytes="):
                spec = range_header.replace("bytes=", "", 1).split(",")[0].strip()
                start_str, _, end_str = spec.partition("-")
                start = int(start_str) if start_str else 0
                end = int(end_str) if end_str else file_size - 1
                end = min(end, file_size - 1)
                if start > end or start < 0:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return

                chunk_len = end - start + 1
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", mime_type)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(chunk_len))
                self.send_header("Cache-Control", "public, max-age=86400")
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
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            with target.open("rb") as handle:
                while True:
                    buf = handle.read(65536)
                    if not buf:
                        break
                    self.wfile.write(buf)

    return CuratorHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Curador visual de Google Takeout")
    parser.add_argument(
        "--takeout",
        default=r"C:\Users\Auxiliar SNIES\Downloads\Takeout",
        help="Ruta a la carpeta Takeout",
    )
    parser.add_argument("--port", type=int, default=8085, help="Puerto HTTP local")
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent.parent / "curator-selection.json"),
        help="Archivo JSON donde se guarda la selección",
    )
    args = parser.parse_args()

    photos_root = discover_photos_root(Path(args.takeout))
    html_path = Path(__file__).resolve().parent / "curator.html"
    output_path = Path(args.output).resolve()

    index_payload = build_index(photos_root)
    handler = make_handler(html_path, photos_root, output_path, index_payload)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Curador disponible en http://127.0.0.1:{args.port}")
    for year in YEARS:
        st = index_payload["stats"][year]
        print(
            f"  {year}: {st['total']} archivos ({st['images']} fotos, {st['videos']} videos, "
            f"excluidos < abr 2022: {st['excludedBeforeApril2022']})"
        )
    server.serve_forever()


if __name__ == "__main__":
    main()
