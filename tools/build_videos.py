"""Export series covers and compile per-year HD MP4 chapters using FFmpeg."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
ROOT_DIR = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from curator import YEARS, discover_photos_root  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
AUDIO_EXTS = (".mp3", ".m4a", ".wav")
CLIP_IMAGE_SEC = 3.2
CLIP_VIDEO_MAX_SEC = 5.0
WIDTH = 1280
HEIGHT = 720
FPS = 30

BLUR_FIT_FILTER = (
    f"split[bg][fg];"
    f"[bg]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
    f"crop={WIDTH}:{HEIGHT},gblur=sigma=22,eq=brightness=-0.18[b];"
    f"[fg]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease[f];"
    f"[b][f]overlay=(W-w)/2:(H-h)/2,setsar=1"
)


def read_image_unicode(path: Path) -> np.ndarray | None:
    """Safely load images from Windows paths containing Unicode/NBSP."""
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except OSError:
        return None


def write_jpeg_unicode(path: Path, img: np.ndarray, quality: int = 88) -> None:
    """Safely write JPEG files to any Windows path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError(f"Failed to encode JPEG for {path}")
    buf.tofile(str(path))


def resolve_media_path(photos_root: Path, item_id: str) -> Path:
    """Convert '2022/IMG_123.jpg' into its full path inside Takeout."""
    year, _, filename = item_id.partition("/")
    return photos_root / f"Fotos del {year}" / filename


def render_cover_16x9(img: np.ndarray, target_w: int = WIDTH, target_h: int = HEIGHT) -> np.ndarray:
    """Create a 16:9 cover with blurred background fill if portrait, or cover-crop if landscape."""
    h, w = img.shape[:2]
    target_ratio = target_w / float(target_h)
    src_ratio = w / float(h)

    if src_ratio >= 1.15:
        if src_ratio > target_ratio:
            new_h = target_h
            new_w = int(round(w * (target_h / float(h))))
        else:
            new_w = target_w
            new_h = int(round(h * (target_w / float(w))))
        resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
        x0 = max(0, (new_w - target_w) // 2)
        y0 = max(0, (new_h - target_h) // 2)
        return resized[y0 : y0 + target_h, x0 : x0 + target_w]

    # Portrait or square: blurred background + centered sharp foreground
    bg_scale = max(target_w / float(w), target_h / float(h))
    bg = cv2.resize(
        img,
        (int(round(w * bg_scale)), int(round(h * bg_scale))),
        interpolation=cv2.INTER_AREA,
    )
    bx = max(0, (bg.shape[1] - target_w) // 2)
    by = max(0, (bg.shape[0] - target_h) // 2)
    bg = bg[by : by + target_h, bx : bx + target_w]
    bg = cv2.GaussianBlur(bg, (55, 55), 0)
    bg = cv2.convertScaleAbs(bg, alpha=0.72, beta=0)

    fg_scale = min(target_w / float(w), target_h / float(h))
    fg_w = max(1, int(round(w * fg_scale)))
    fg_h = max(1, int(round(h * fg_scale)))
    fg = cv2.resize(img, (fg_w, fg_h), interpolation=cv2.INTER_AREA)
    fx = (target_w - fg_w) // 2
    fy = (target_h - fg_h) // 2
    bg[fy : fy + fg_h, fx : fx + fg_w] = fg
    return bg


def export_covers(selection: dict, photos_root: Path, covers_dir: Path) -> None:
    """Export hero.jpg and thumb-<year>.jpg into assets/covers/."""
    hero_id = selection.get("heroImage")
    if hero_id:
        hero_img = read_image_unicode(resolve_media_path(photos_root, hero_id))
        if hero_img is not None:
            h, w = hero_img.shape[:2]
            if w > 1920:
                scale = 1920.0 / float(w)
                hero_img = cv2.resize(
                    hero_img, (1920, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA
                )
            write_jpeg_unicode(covers_dir / "hero.jpg", hero_img, quality=88)
            print(f"Exported hero cover: {covers_dir / 'hero.jpg'}")

    thumbs = selection.get("thumbnails") or {}
    for year in YEARS:
        thumb_id = thumbs.get(year)
        if not thumb_id:
            continue
        img = read_image_unicode(resolve_media_path(photos_root, thumb_id))
        if img is None:
            continue
        cover = render_cover_16x9(img, WIDTH, HEIGHT)
        out_path = covers_dir / f"thumb-{year}.jpg"
        write_jpeg_unicode(out_path, cover, quality=88)
        print(f"Exported {year} thumbnail: {out_path}")


def run_ffmpeg(args: list[str]) -> None:
    """Run FFmpeg and raise a descriptive error on failure."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {' '.join(cmd)}\n{proc.stderr}")


def probe_duration(media_path: Path) -> float:
    """Probe media duration in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return 0.0
    try:
        return float(proc.stdout.strip())
    except ValueError:
        return 0.0


def find_music_file(music_dir: Path, year: str) -> Path | None:
    """Locate music/<year>.mp3|.m4a|.wav if present."""
    for ext in AUDIO_EXTS:
        candidate = music_dir / f"{year}{ext}"
        if candidate.is_file():
            return candidate
    return None


def mux_audio(video_only: Path, output_mp4: Path, music_file: Path | None) -> None:
    """Attach music with fade-in/out (or silent AAC track) without re-encoding video."""
    duration = max(1.0, probe_duration(video_only))
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = output_mp4.with_suffix(".tmp.mp4")

    if music_file is not None:
        fade_out_start = max(0.5, duration - 2.5)
        audio_filter = (
            f"afade=t=in:st=0:d=1.5,"
            f"afade=t=out:st={fade_out_start:.2f}:d=2.5"
        )
        run_ffmpeg(
            [
                "-i",
                str(video_only),
                "-stream_loop",
                "-1",
                "-i",
                str(music_file),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-af",
                audio_filter,
                "-t",
                f"{duration:.2f}",
                "-movflags",
                "+faststart",
                str(tmp_out),
            ]
        )
    else:
        run_ffmpeg(
            [
                "-i",
                str(video_only),
                "-f",
                "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(tmp_out),
            ]
        )

    tmp_out.replace(output_mp4)


def render_segment(src_path: Path, seg_path: Path) -> bool:
    """Render one image or video clip into a normalized 1280x720 30fps H.264 segment."""
    ext = src_path.suffix.lower()
    if ext in IMAGE_EXTS:
        # Normalize orientation via OpenCV (respects EXIF) into a temp JPEG so FFmpeg gets upright pixels
        img = read_image_unicode(src_path)
        if img is None:
            return False
        temp_img = seg_path.with_suffix(".src.jpg")
        write_jpeg_unicode(temp_img, img, quality=92)
        fade_out_st = CLIP_IMAGE_SEC - 0.35
        vf = f"{BLUR_FIT_FILTER},fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.2f}:d=0.35"
        try:
            run_ffmpeg(
                [
                    "-loop",
                    "1",
                    "-t",
                    f"{CLIP_IMAGE_SEC:.2f}",
                    "-i",
                    str(temp_img),
                    "-vf",
                    vf,
                    "-r",
                    str(FPS),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "23",
                    "-pix_fmt",
                    "yuv420p",
                    "-an",
                    str(seg_path),
                ]
            )
            return True
        except RuntimeError as exc:
            print(f"  [skip] {src_path.name}: {exc}")
            return False
        finally:
            temp_img.unlink(missing_ok=True)

    # Video clip
    raw_dur = probe_duration(src_path)
    clip_dur = min(CLIP_VIDEO_MAX_SEC, raw_dur if raw_dur > 0.5 else CLIP_VIDEO_MAX_SEC)
    fade_out_st = max(0.4, clip_dur - 0.35)
    vf = f"{BLUR_FIT_FILTER},fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_st:.2f}:d=0.35"
    try:
        run_ffmpeg(
            [
                "-t",
                f"{clip_dur:.2f}",
                "-i",
                str(src_path),
                "-vf",
                vf,
                "-r",
                str(FPS),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(seg_path),
            ]
        )
        return True
    except RuntimeError as exc:
        print(f"  [skip] {src_path.name}: {exc}")
        return False


def build_year_video(
    year: str,
    item_ids: list[str],
    photos_root: Path,
    videos_dir: Path,
    music_dir: Path,
) -> dict | None:
    """Compile all selected clips for a year into media/videos/cap-<year>.mp4."""
    if not item_ids:
        print(f"Year {year}: no items selected, skipping.")
        return None

    output_mp4 = videos_dir / f"cap-{year}.mp4"
    music_file = find_music_file(music_dir, year)

    with tempfile.TemporaryDirectory(prefix=f"ucla-{year}-") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        segments: list[Path] = []
        for idx, item_id in enumerate(item_ids):
            src_path = resolve_media_path(photos_root, item_id)
            if not src_path.is_file():
                continue
            seg_path = tmp_dir / f"seg_{idx:03d}.mp4"
            if render_segment(src_path, seg_path):
                segments.append(seg_path)

        if not segments:
            print(f"Year {year}: no valid segments rendered, skipping.")
            return None

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{seg.as_posix()}'" for seg in segments),
            encoding="utf-8",
        )
        video_only = tmp_dir / "video_only.mp4"
        run_ffmpeg(
            [
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(video_only),
            ]
        )
        mux_audio(video_only, output_mp4, music_file)

    dur = probe_duration(output_mp4)
    size_mb = output_mp4.stat().st_size / (1024 * 1024)
    audio_note = music_file.name if music_file else "silencio (sin canción aún)"
    print(f"Year {year}: {output_mp4} | {dur:.1f}s | {size_mb:.1f} MB | audio={audio_note}")
    return {"year": year, "path": str(output_mp4), "durationSec": dur, "sizeMB": round(size_mb, 2)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile covers and HD chapter videos")
    parser.add_argument("--takeout", default=r"C:\Users\Auxiliar SNIES\Downloads\Takeout")
    parser.add_argument("--selection", default=str(ROOT_DIR / "curator-selection.json"))
    parser.add_argument("--years", nargs="*", default=YEARS)
    parser.add_argument(
        "--mux-audio-only",
        action="store_true",
        help="Attach music/<year>.mp3 to already rendered cap-<year>.mp4 files without re-encoding video",
    )
    args = parser.parse_args()

    videos_dir = ROOT_DIR / "media" / "videos"
    covers_dir = ROOT_DIR / "assets" / "covers"
    music_dir = ROOT_DIR / "music"

    if args.mux_audio_only:
        for year in args.years:
            mp4_path = videos_dir / f"cap-{year}.mp4"
            if not mp4_path.is_file():
                print(f"Year {year}: {mp4_path} not found, skipping.")
                continue
            music_file = find_music_file(music_dir, year)
            if music_file is None:
                print(f"Year {year}: no audio file in {music_dir}, keeping existing audio.")
                continue
            mux_audio(mp4_path, mp4_path, music_file)
            print(f"Year {year}: muxed {music_file.name} -> {mp4_path}")
        return

    selection = json.loads(Path(args.selection).read_text(encoding="utf-8"))
    photos_root = discover_photos_root(Path(args.takeout))

    export_covers(selection, photos_root, covers_dir)

    results = []
    for year in args.years:
        if year not in YEARS:
            continue
        res = build_year_video(
            year,
            (selection.get("episodes") or {}).get(year, []),
            photos_root,
            videos_dir,
            music_dir,
        )
        if res:
            results.append(res)

    summary_path = ROOT_DIR / "media" / "build-summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
