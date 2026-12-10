"""Build a clean `deploy/` folder containing only production web assets for Cloudflare Pages."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DEPLOY_DIR = ROOT_DIR / "deploy"
MAX_CF_FILE_BYTES = 25 * 1024 * 1024

FILES_TO_COPY = [
    "index.html",
    "robots.txt",
    "_headers",
]

DIRS_TO_COPY = [
    "css",
    "js",
    "data",
    "assets",
]


def main() -> None:
    if DEPLOY_DIR.exists():
        shutil.rmtree(DEPLOY_DIR)
    DEPLOY_DIR.mkdir(parents=True)

    for rel in FILES_TO_COPY:
        src = ROOT_DIR / rel
        if src.is_file():
            shutil.copy2(src, DEPLOY_DIR / rel)

    for rel in DIRS_TO_COPY:
        src = ROOT_DIR / rel
        if src.is_dir():
            shutil.copytree(src, DEPLOY_DIR / rel)

    videos_src = ROOT_DIR / "media" / "videos"
    videos_dst = DEPLOY_DIR / "media" / "videos"
    videos_dst.mkdir(parents=True, exist_ok=True)

    oversized: list[str] = []
    total_bytes = 0
    file_count = 0

    for mp4 in sorted(videos_src.glob("cap-*.mp4")):
        shutil.copy2(mp4, videos_dst / mp4.name)

    for item in DEPLOY_DIR.rglob("*"):
        if item.is_file():
            size = item.stat().st_size
            total_bytes += size
            file_count += 1
            if size > MAX_CF_FILE_BYTES:
                oversized.append(f"{item.relative_to(DEPLOY_DIR)} ({size / (1024 * 1024):.2f} MB)")

    print(f"Deploy folder ready: {DEPLOY_DIR}")
    print(f"Total files: {file_count} | Total size: {total_bytes / (1024 * 1024):.2f} MB")
    if oversized:
        print("WARNING: Files exceeding Cloudflare Pages 25 MB limit:")
        for entry in oversized:
            print(f"  - {entry}")
        raise SystemExit(1)
    print("All files are under Cloudflare Pages' 25 MB per-file limit.")


if __name__ == "__main__":
    main()
