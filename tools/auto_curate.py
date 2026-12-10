"""Automated local face-recognition curator for Google Takeout photos and videos."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from curator import YEARS, build_index, discover_photos_root, save_selection_atomic  # noqa: E402

DEFAULT_REF_SOLO_A = (
    r"C:\Users\Auxiliar SNIES\.gemini\antigravity\brain\ab2359aa-ec6e-4690-92f5-85dd79582c36"
    r"\.user_uploaded\media_1796849307616_c58ba5c5.jpg"
)
DEFAULT_REF_SOLO_B = (
    r"C:\Users\Auxiliar SNIES\.gemini\antigravity\brain\ab2359aa-ec6e-4690-92f5-85dd79582c36"
    r"\.user_uploaded\media_1796849311304_75cc1cac.jpg"
)
DEFAULT_REF_JOINTS = [
    (
        r"C:\Users\Auxiliar SNIES\.gemini\antigravity\brain\ab2359aa-ec6e-4690-92f5-85dd79582c36"
        r"\.user_uploaded\media_1796849292600_2f5f5e41.jpg"
    ),
    (
        r"C:\Users\Auxiliar SNIES\.gemini\antigravity\brain\ab2359aa-ec6e-4690-92f5-85dd79582c36"
        r"\.user_uploaded\media_1796849298101_99a2b4cc.jpg"
    ),
    (
        r"C:\Users\Auxiliar SNIES\.gemini\antigravity\brain\ab2359aa-ec6e-4690-92f5-85dd79582c36"
        r"\.user_uploaded\media_1796849316375_f7eaca42.jpg"
    ),
]

SIM_THRESHOLD = 0.36
BURST_WINDOW_SEC = 180
MAX_PER_YEAR = 45
MAX_DIM = 1024


def read_image_unicode(path: Path) -> np.ndarray | None:
    """Safely load images from Windows paths containing non-ASCII or NBSP characters."""
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except OSError:
        return None


def resize_for_detection(img: np.ndarray, max_dim: int = MAX_DIM) -> np.ndarray:
    """Resize large images down to max_dim on the longest edge for fast face detection."""
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest <= max_dim:
        return img
    scale = max_dim / float(longest)
    return cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)


def extract_faces_and_embeddings(
    img: np.ndarray,
    detector: cv2.FaceDetectorYN,
    recognizer: cv2.FaceRecognizerSF,
) -> list[np.ndarray]:
    """Detect faces in an image and return SFace feature embeddings."""
    resized = resize_for_detection(img)
    h, w = resized.shape[:2]
    detector.setInputSize((w, h))
    _, faces = detector.detect(resized)
    if faces is None or len(faces) == 0:
        return []

    embeddings: list[np.ndarray] = []
    for face in faces:
        aligned = recognizer.alignCrop(resized, face)
        feat = recognizer.feature(aligned)
        embeddings.append(feat.copy())
    return embeddings


def max_similarity(
    recognizer: cv2.FaceRecognizerSF,
    embedding: np.ndarray,
    refs: list[np.ndarray],
) -> float:
    """Compute highest cosine similarity between a face embedding and a reference list."""
    best = -1.0
    for ref in refs:
        score = float(recognizer.match(embedding, ref, cv2.FaceRecognizerSF_FR_COSINE))
        if score > best:
            best = score
    return best


def best_couple_match(
    recognizer: cv2.FaceRecognizerSF,
    embeddings: list[np.ndarray],
    refs_a: list[np.ndarray],
    refs_b: list[np.ndarray],
    threshold: float = SIM_THRESHOLD,
) -> float | None:
    """Return combined similarity score if two distinct faces match Person A and Person B."""
    if len(embeddings) < 2:
        return None

    scores_a = [max_similarity(recognizer, emb, refs_a) for emb in embeddings]
    scores_b = [max_similarity(recognizer, emb, refs_b) for emb in embeddings]

    best_pair: float | None = None
    for idx_a, sa in enumerate(scores_a):
        if sa < threshold:
            continue
        for idx_b, sb in enumerate(scores_b):
            if idx_b == idx_a or sb < threshold:
                continue
            combined = sa + sb
            if best_pair is None or combined > best_pair:
                best_pair = combined
    return best_pair


def compute_sharpness(img: np.ndarray) -> float:
    """Estimate image sharpness using Laplacian variance."""
    small = resize_for_detection(img, 640)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def build_references(
    detector: cv2.FaceDetectorYN,
    recognizer: cv2.FaceRecognizerSF,
    solo_a_path: Path,
    solo_b_path: Path,
    joint_paths: list[Path],
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Build multi-embedding reference sets for Person A and Person B."""
    img_a = read_image_unicode(solo_a_path)
    img_b = read_image_unicode(solo_b_path)
    if img_a is None or img_b is None:
        raise RuntimeError("Could not read solo reference images.")

    emb_a_list = extract_faces_and_embeddings(img_a, detector, recognizer)
    emb_b_list = extract_faces_and_embeddings(img_b, detector, recognizer)
    if not emb_a_list or not emb_b_list:
        raise RuntimeError("Could not detect faces in one or both solo reference images.")

    refs_a = [emb_a_list[0]]
    refs_b = [emb_b_list[0]]

    for jp in joint_paths:
        j_img = read_image_unicode(jp)
        if j_img is None:
            continue
        j_embs = extract_faces_and_embeddings(j_img, detector, recognizer)
        if len(j_embs) < 2:
            continue
        for emb in j_embs:
            sim_a = max_similarity(recognizer, emb, refs_a[:1])
            sim_b = max_similarity(recognizer, emb, refs_b[:1])
            if sim_a >= sim_b and sim_a >= 0.30:
                refs_a.append(emb)
            elif sim_b > sim_a and sim_b >= 0.30:
                refs_b.append(emb)

    if len(refs_a) < 2 or len(refs_b) < 2:
        raise RuntimeError(
            f"Expected multiple reference embeddings per person, got A={len(refs_a)}, B={len(refs_b)}."
        )
    return refs_a, refs_b


def evaluate_video(
    video_path: Path,
    detector: cv2.FaceDetectorYN,
    recognizer: cv2.FaceRecognizerSF,
    refs_a: list[np.ndarray],
    refs_b: list[np.ndarray],
    threshold: float,
) -> tuple[float, float, bool] | None:
    """Sample 3 frames (20%, 50%, 80%) of a video and check for both faces."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None
    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_frames <= 0:
            return None
        for frac in (0.2, 0.5, 0.8):
            frame_idx = max(0, min(total_frames - 1, int(total_frames * frac)))
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            embs = extract_faces_and_embeddings(frame, detector, recognizer)
            pair_score = best_couple_match(recognizer, embs, refs_a, refs_b, threshold)
            if pair_score is not None:
                h, w = frame.shape[:2]
                return pair_score, compute_sharpness(frame), (w > h)
    finally:
        cap.release()
    return None


def deduplicate_bursts(matches: list[dict], window_sec: int = BURST_WINDOW_SEC) -> list[dict]:
    """Keep the highest-quality item from consecutive matches within window_sec."""
    if not matches:
        return []
    ordered = sorted(matches, key=lambda m: m["timestamp"])
    deduped: list[dict] = []
    cluster: list[dict] = [ordered[0]]

    for item in ordered[1:]:
        if item["timestamp"] - cluster[-1]["timestamp"] <= window_sec:
            cluster.append(item)
        else:
            deduped.append(max(cluster, key=lambda m: m["quality"]))
            cluster = [item]

    deduped.append(max(cluster, key=lambda m: m["quality"]))
    return deduped


def balance_chronologically(items: list[dict], max_items: int = MAX_PER_YEAR) -> list[dict]:
    """Evenly sample up to max_items chronologically by picking best item per bucket."""
    if len(items) <= max_items:
        return items
    ordered = sorted(items, key=lambda m: m["timestamp"])
    bucket_size = len(ordered) / float(max_items)
    selected: list[dict] = []
    for i in range(max_items):
        start = int(i * bucket_size)
        end = max(start + 1, int((i + 1) * bucket_size))
        bucket = ordered[start:end]
        selected.append(max(bucket, key=lambda m: m["quality"]))
    return selected


def pick_best_image(matches: list[dict], prefer_landscape: bool = True) -> dict | None:
    """Pick the highest quality image match, preferring landscape orientation."""
    images = [m for m in matches if m["kind"] == "image"]
    if not images:
        return None
    if prefer_landscape:
        landscapes = [m for m in images if m["isLandscape"]]
        if landscapes:
            return max(landscapes, key=lambda m: m["quality"])
    return max(images, key=lambda m: m["quality"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto-curate couple photos with OpenCV YuNet + SFace")
    parser.add_argument("--takeout", default=r"C:\Users\Auxiliar SNIES\Downloads\Takeout")
    parser.add_argument(
        "--output",
        default=str(TOOLS_DIR.parent / "curator-selection.json"),
    )
    parser.add_argument("--threshold", type=float, default=SIM_THRESHOLD)
    args = parser.parse_args()

    models_dir = TOOLS_DIR / "models"
    yunet_path = models_dir / "face_detection_yunet_2023mar.onnx"
    sface_path = models_dir / "face_recognition_sface_2021dec.onnx"
    if not yunet_path.is_file() or not sface_path.is_file():
        raise FileNotFoundError(f"Missing ONNX models inside {models_dir}")

    detector = cv2.FaceDetectorYN.create(
        str(yunet_path), "", (320, 320), score_threshold=0.75, nms_threshold=0.3, top_k=5000
    )
    recognizer = cv2.FaceRecognizerSF.create(str(sface_path), "")

    refs_a, refs_b = build_references(
        detector,
        recognizer,
        Path(DEFAULT_REF_SOLO_A),
        Path(DEFAULT_REF_SOLO_B),
        [Path(p) for p in DEFAULT_REF_JOINTS],
    )
    print(f"Reference embeddings built: Person A={len(refs_a)}, Person B={len(refs_b)}")

    photos_root = discover_photos_root(Path(args.takeout))
    index_data = build_index(photos_root)

    all_matches: list[dict] = []
    thumbnails: dict[str, str] = {}
    episodes: dict[str, list[str]] = {}

    for year in YEARS:
        folder = photos_root / f"Fotos del {year}"
        year_items = [item for item in index_data["itemsByYear"][year] if not item["hidden"]]
        raw_matches: list[dict] = []

        for item in year_items:
            file_path = folder / item["filename"]
            if item["kind"] == "image":
                img = read_image_unicode(file_path)
                if img is None:
                    continue
                embs = extract_faces_and_embeddings(img, detector, recognizer)
                pair_score = best_couple_match(recognizer, embs, refs_a, refs_b, args.threshold)
                if pair_score is None:
                    continue
                h, w = img.shape[:2]
                sharpness = compute_sharpness(img)
                is_landscape = w > h
            else:
                res = evaluate_video(file_path, detector, recognizer, refs_a, refs_b, args.threshold)
                if res is None:
                    continue
                pair_score, sharpness, is_landscape = res

            quality = pair_score * 100.0 + min(sharpness, 500.0) * 0.05
            raw_matches.append(
                {
                    "id": item["id"],
                    "year": year,
                    "kind": item["kind"],
                    "timestamp": item["timestamp"],
                    "pairScore": pair_score,
                    "sharpness": sharpness,
                    "isLandscape": is_landscape,
                    "quality": quality,
                }
            )

        deduped = deduplicate_bursts(raw_matches)
        final_items = balance_chronologically(deduped, MAX_PER_YEAR)
        episodes[year] = [m["id"] for m in final_items]

        thumb_item = pick_best_image(final_items or raw_matches, prefer_landscape=True)
        if thumb_item:
            thumbnails[year] = thumb_item["id"]
        all_matches.extend(final_items or raw_matches)

        print(
            f"Year {year}: scanned={len(year_items)} | couple_matches={len(raw_matches)} | "
            f"post_dedup={len(deduped)} | final_selected={len(episodes[year])} | "
            f"thumb={thumbnails.get(year)}"
        )

    hero_item = pick_best_image(all_matches, prefer_landscape=True)
    hero_id = hero_item["id"] if hero_item else None
    print(f"Series heroImage: {hero_id}")

    save_selection_atomic(
        Path(args.output).resolve(),
        {
            "heroImage": hero_id,
            "thumbnails": thumbnails,
            "episodes": episodes,
        },
    )
    print(f"Saved selection to {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
