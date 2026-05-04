#!/usr/bin/env python3
"""
Blazing Tails — Parallel Batch Image Generator
Reads _all_scenes.json and generates all 420 scene images via Pollinations.ai.

Usage:
    python batch_generate.py                          # default scenes file
    python batch_generate.py --workers 5              # 5 parallel workers
    python batch_generate.py --edition pearls-vol1    # one edition only
    python batch_generate.py --dry-run                # preview only
    python batch_generate.py --scenes-file /path/to/custom.json
"""

import argparse
import json
import time
import threading
import urllib.parse
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

# ── Defaults ──────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
DEFAULT_SCENES = (
    Path(__file__).parent.parent
    / "Porn Magazine"
    / "characters"
    / "_all_scenes.json"
)
DEFAULT_OUTPUT_DIR = SCRIPT_DIR / "outputs"
PROGRESS_LOG = DEFAULT_OUTPUT_DIR / "batch_progress.json"

POLLINATIONS_BASE = "https://image.pollinations.ai/prompt"
RATE_DELAY = 3.0   # seconds between requests per worker
IMAGE_WIDTH = 768
IMAGE_HEIGHT = 1024
IMAGE_MODEL = "flux"

# Thread-safe print lock
_print_lock = threading.Lock()
_counter_lock = threading.Lock()
_completed = 0
_total = 0


def tprint(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


def load_scenes(scenes_file: Path) -> list[dict]:
    with open(scenes_file, "r") as f:
        data = json.load(f)
    return data["scenes"]


def parse_scene_id(scene_id: str) -> tuple[str, str, int]:
    """Return (edition, char_id, scene_num) from a scene_id like
    'pearls-vol1-mara-prescott-scene03'."""
    # Last token is sceneXX
    parts = scene_id.rsplit("-", 1)
    char_path = parts[0]          # e.g. pearls-vol1-mara-prescott
    scene_token = parts[1]        # e.g. scene03
    scene_num = int(scene_token.replace("scene", ""))

    # Edition is first two dash-tokens
    edition_parts = char_path.split("-", 2)
    edition = "-".join(edition_parts[:2])   # pearls-vol1
    char_id = char_path                     # pearls-vol1-mara-prescott
    return edition, char_id, scene_num


def output_path(base_dir: Path, edition: str, char_id: str, scene_num: int) -> Path:
    return base_dir / edition / char_id / f"scene_{scene_num}.jpg"


def build_url(scene: dict) -> str:
    prompt_encoded = urllib.parse.quote(scene["prompt"])
    params = urllib.parse.urlencode({
        "width": IMAGE_WIDTH,
        "height": IMAGE_HEIGHT,
        "model": IMAGE_MODEL,
        "seed": scene.get("seed", 42),
        "nologo": "true",
        "enhance": "false",
    })
    return f"{POLLINATIONS_BASE}/{prompt_encoded}?{params}"


def download_image(url: str, dest: Path, timeout: int = 120) -> bool:
    """Download image from URL to dest path. Returns True on success."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "BlaizingTailsBatchGen/1.0 (+https://nyctailblazers.com)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
            if len(data) < 1000:
                return False  # Likely an error response, not an image
            with open(dest, "wb") as f:
                f.write(data)
        return True
    except Exception as e:
        tprint(f"    ERROR downloading {dest.name}: {e}")
        return False


def load_progress(log_path: Path) -> dict:
    if log_path.exists():
        with open(log_path) as f:
            return json.load(f)
    return {"generated": [], "failed": [], "started": str(datetime.now()), "last_updated": ""}


def save_progress(log_path: Path, progress: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    progress["last_updated"] = str(datetime.now())
    with _print_lock:
        with open(log_path, "w") as f:
            json.dump(progress, f, indent=2)


_progress: dict = {}
_progress_lock = threading.Lock()


def process_scene(
    scene: dict,
    base_dir: Path,
    dry_run: bool,
    progress: dict,
) -> dict:
    global _completed

    edition, char_id, scene_num = parse_scene_id(scene["scene_id"])
    dest = output_path(base_dir, edition, char_id, scene_num)
    scene_id = scene["scene_id"]

    # Update global counter
    with _counter_lock:
        _completed += 1
        idx = _completed

    label = f"[{idx}/{_total}] {edition} / {scene['character']} scene {scene_num}/5"

    # Skip if already done
    if dest.exists() and dest.stat().st_size > 1000:
        tprint(f"  SKIP  {label} — already exists")
        return {"scene_id": scene_id, "status": "skipped", "path": str(dest)}

    tprint(f"  GEN   {label} — via pollinations")

    if dry_run:
        return {"scene_id": scene_id, "status": "dry-run", "path": str(dest)}

    url = build_url(scene)
    success = download_image(url, dest)

    # Rate limiting — always wait even on failure
    time.sleep(RATE_DELAY)

    result = {
        "scene_id": scene_id,
        "status": "ok" if success else "failed",
        "path": str(dest),
        "timestamp": str(datetime.now()),
    }

    with _progress_lock:
        if success:
            _progress["generated"].append(scene_id)
        else:
            _progress["failed"].append(scene_id)
        save_progress(PROGRESS_LOG, _progress)

    return result


def main() -> None:
    global _total, _progress

    parser = argparse.ArgumentParser(
        description="Blazing Tails — parallel batch image generator"
    )
    parser.add_argument(
        "--scenes-file",
        type=Path,
        default=DEFAULT_SCENES,
        help="Path to _all_scenes.json (default: %(default)s)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Base output directory (default: %(default)s)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Number of parallel workers (default: 3)",
    )
    parser.add_argument(
        "--edition",
        type=str,
        default=None,
        help="Only generate scenes for this edition (e.g. pearls-vol1)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be generated without downloading",
    )
    args = parser.parse_args()

    # Load scenes
    if not args.scenes_file.exists():
        print(f"ERROR: scenes file not found: {args.scenes_file}")
        raise SystemExit(1)

    scenes = load_scenes(args.scenes_file)

    # Filter by edition if requested
    if args.edition:
        scenes = [
            s for s in scenes
            if s["scene_id"].startswith(args.edition + "-")
        ]
        if not scenes:
            print(f"ERROR: no scenes found for edition '{args.edition}'")
            raise SystemExit(1)

    _total = len(scenes)
    _progress = load_progress(PROGRESS_LOG)

    already_done = set(_progress.get("generated", []))
    pending = [s for s in scenes if s["scene_id"] not in already_done]

    print(f"Blazing Tails Batch Generator")
    print(f"  Scenes file : {args.scenes_file}")
    print(f"  Total scenes: {_total}")
    print(f"  Already done: {len(already_done)}")
    print(f"  To generate : {len(pending)}")
    print(f"  Workers     : {args.workers}")
    print(f"  Output dir  : {args.output_dir}")
    if args.edition:
        print(f"  Edition     : {args.edition}")
    if args.dry_run:
        print(f"  DRY RUN     : no images will be downloaded")
    print()

    if not pending:
        print("Nothing to do — all scenes already generated.")
        return

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                process_scene,
                scene,
                args.output_dir,
                args.dry_run,
                _progress,
            ): scene
            for scene in scenes  # submit all; process_scene skips already-done
        }
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                scene = futures[future]
                tprint(f"  FATAL {scene['scene_id']}: {e}")
                results.append({"scene_id": scene["scene_id"], "status": "error", "error": str(e)})

    # Summary
    ok = sum(1 for r in results if r["status"] == "ok")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    failed = sum(1 for r in results if r["status"] in ("failed", "error"))
    dry = sum(1 for r in results if r["status"] == "dry-run")

    print()
    print(f"Done.")
    print(f"  Generated : {ok}")
    print(f"  Skipped   : {skipped}")
    print(f"  Dry-run   : {dry}")
    print(f"  Failed    : {failed}")
    if failed:
        print(f"  (check {PROGRESS_LOG} for failed scene IDs)")


if __name__ == "__main__":
    main()
