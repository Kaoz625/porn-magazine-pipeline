#!/usr/bin/env python3
"""
Batch image generator for Blazing Tails magazine.
2,520 images for one full run (all 14 editions).
30,240 images for a full year (x 12 monthly issues).

Usage:
  python batch_generate.py                           # generate all 2520 images
  python batch_generate.py --workers 5               # 5 parallel workers
  python batch_generate.py --edition pearls-vol1     # one edition only
  python batch_generate.py --dry-run                 # print prompts, no generation
  python batch_generate.py --provider nvidia         # force specific provider
  python batch_generate.py --resume                  # skip already-generated images
  python batch_generate.py --limit 3                 # only generate first N images
"""

import argparse
import base64
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
DEFAULT_SCENES = (
    SCRIPT_DIR.parent
    / "Porn Magazine"
    / "characters"
    / "_all_scenes.json"
)
DEFAULT_OUTPUT_DIR = SCRIPT_DIR / "outputs"
PROGRESS_LOG = DEFAULT_OUTPUT_DIR / "batch_progress.json"

RATE_DELAY = 12.0  # seconds between requests per worker thread (Pollinations rate limit)
MIN_IMAGE_BYTES = 5 * 1024  # 5 KB — files smaller than this are considered bad

# ── Thread-safe globals ───────────────────────────────────────────────────────
_print_lock = threading.Lock()
_counter_lock = threading.Lock()
_progress_lock = threading.Lock()
_completed = 0
_total = 0
_progress: dict = {}
_provider_stats: dict = {}


def tprint(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


# ── Provider implementations ──────────────────────────────────────────────────

def _try_pollinations(prompt: str, path: Path) -> None:
    """Pollinations.ai — free, no key required. Retries on 429 with backoff."""
    url = (
        f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"
        f"?width=1280&height=720&model=flux&nologo=true&seed={int(time.time())}"
    )
    delays = [30, 90, 180]
    for attempt, wait in enumerate([0] + delays):
        if wait:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) < 1000:
                raise RuntimeError(f"Response too small ({len(data)} bytes)")
            path.write_bytes(data)
            return
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < len(delays):
                continue
            raise
        except Exception:
            if attempt < len(delays):
                continue
            raise


def _try_nvidia(prompt: str, path: Path) -> None:
    """NVIDIA NIM — free tier, needs NVIDIA_API_KEY env var."""
    key = os.environ.get("NVIDIA_API_KEY", "")
    if not key:
        raise RuntimeError("NVIDIA_API_KEY not set")
    body = json.dumps({
        "model": "nvidia/flux.1-schnell",
        "prompt": prompt,
        "n": 1,
        "size": "1280x720",
    }).encode()
    req = urllib.request.Request(
        "https://integrate.api.nvidia.com/v1/images/generations",
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    if data["data"][0].get("b64_json"):
        path.write_bytes(base64.b64decode(data["data"][0]["b64_json"]))
    else:
        img_url = data["data"][0]["url"]
        req2 = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req2, timeout=60) as r:
            path.write_bytes(r.read())


def _try_together(prompt: str, path: Path) -> None:
    """Together.ai — free 3-month promo, needs TOGETHER_API_KEY env var."""
    key = os.environ.get("TOGETHER_API_KEY", "")
    if not key:
        raise RuntimeError("TOGETHER_API_KEY not set")
    body = json.dumps({
        "model": "black-forest-labs/FLUX.1-schnell-Free",
        "prompt": prompt,
        "n": 1,
        "width": 1280,
        "height": 720,
        "steps": 4,
    }).encode()
    req = urllib.request.Request(
        "https://api.together.xyz/v1/images/generations",
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.loads(r.read())
    b64 = data["data"][0].get("b64_json") or data["data"][0].get("image")
    if b64:
        path.write_bytes(base64.b64decode(b64))
    else:
        url = data["data"][0]["url"]
        req2 = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req2, timeout=60) as r:
            path.write_bytes(r.read())


def _try_cloudflare(prompt: str, path: Path) -> None:
    """Cloudflare Workers AI — free 10k neurons/day, needs CF_ACCOUNT_ID + CF_API_TOKEN."""
    account_id = os.environ.get("CF_ACCOUNT_ID", "")
    token = os.environ.get("CF_API_TOKEN", "")
    if not account_id or not token:
        raise RuntimeError("CF_ACCOUNT_ID/CF_API_TOKEN not set")
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
        f"/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    body = json.dumps({"prompt": prompt, "num_steps": 4}).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    # CF returns raw image bytes for image models, but may return JSON on error
    if data[:1] == b"{":
        parsed = json.loads(data)
        path.write_bytes(base64.b64decode(parsed["result"]["image"]))
    else:
        path.write_bytes(data)


def _try_huggingface(prompt: str, path: Path) -> None:
    """Hugging Face Inference API — free 100K credits/month, HF_TOKEN optional."""
    key = os.environ.get("HF_TOKEN", "")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = json.dumps({
        "inputs": prompt,
        "parameters": {"num_inference_steps": 4},
    }).encode()
    req = urllib.request.Request(
        "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-schnell",
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    if len(data) < 1000:
        raise RuntimeError(f"HF response too small ({len(data)} bytes) — likely rate limited")
    path.write_bytes(data)


def _try_fal(prompt: str, path: Path) -> None:
    """fal.ai — paid last resort, needs FAL_KEY env var."""
    key = os.environ.get("FAL_KEY", "")
    if not key:
        raise RuntimeError("FAL_KEY not set")
    try:
        import fal_client  # type: ignore
    except ImportError:
        raise RuntimeError("fal_client not installed — run: pip install fal-client")
    try:
        import requests as _req  # type: ignore
    except ImportError:
        raise RuntimeError("requests not installed — run: pip install requests")
    result = fal_client.subscribe(
        "fal-ai/flux/schnell",
        arguments={"prompt": prompt, "image_size": "landscape_16_9", "num_images": 1},
    )
    url = result["images"][0]["url"]
    r = _req.get(url, timeout=60)
    r.raise_for_status()
    path.write_bytes(r.content)


# ── Provider chain (order = free-first) ──────────────────────────────────────

PROVIDERS = [
    ("pollinations", _try_pollinations),
    ("nvidia",       _try_nvidia),
    ("together",     _try_together),
    ("cloudflare",   _try_cloudflare),
    ("huggingface",  _try_huggingface),
    ("fal",          _try_fal),
]

PROVIDER_NAMES = [name for name, _ in PROVIDERS]


# ── Output path helper ────────────────────────────────────────────────────────

def scene_output_path(base_dir: Path, scene: dict) -> Path:
    """outputs/{edition}/{char_id}/{role}.jpg"""
    edition = scene["edition"]
    # character_id already includes edition prefix (e.g. pearls-vol1-mara-prescott)
    # strip the edition prefix to keep the folder hierarchy clean but use full char_id
    char_id = scene["character_id"]
    role = scene["role"]
    scene_num = scene["scene_number"]
    return base_dir / edition / char_id / f"s{scene_num:02d}-{role}.jpg"


# ── Core generation with fallback chain ──────────────────────────────────────

def generate_image(
    scene: dict,
    base_dir: Path,
    dry_run: bool,
    force_provider: str | None,
) -> dict:
    """Try providers in order, return result dict."""
    global _completed

    dest = scene_output_path(base_dir, scene)
    scene_id = scene["scene_id"]

    with _counter_lock:
        _completed += 1
        idx = _completed

    label = f"[{idx}/{_total}] {scene['character']} {scene['scene_type']} {scene['role']}"

    # Resume: skip if file exists and is large enough
    if dest.exists() and dest.stat().st_size >= MIN_IMAGE_BYTES:
        tprint(f"  SKIP  {label} — already exists ({dest.stat().st_size // 1024}KB)")
        return {"scene_id": scene_id, "status": "skipped", "path": str(dest)}

    if dry_run:
        tprint(f"  DRY   {label}")
        tprint(f"        prompt: {scene['prompt'][:100]}...")
        tprint(f"        output: {dest}")
        return {"scene_id": scene_id, "status": "dry-run", "path": str(dest)}

    dest.parent.mkdir(parents=True, exist_ok=True)

    # Build provider list for this image
    if force_provider:
        chain = [(n, fn) for n, fn in PROVIDERS if n == force_provider]
        if not chain:
            raise RuntimeError(f"Unknown provider: {force_provider}")
    else:
        chain = PROVIDERS

    last_error = None
    used_provider = None

    for provider_name, provider_fn in chain:
        try:
            provider_fn(scene["prompt"], dest)
            # Verify file is a real image
            if not dest.exists() or dest.stat().st_size < MIN_IMAGE_BYTES:
                raise RuntimeError(
                    f"Output file too small ({dest.stat().st_size if dest.exists() else 0} bytes)"
                )
            used_provider = provider_name
            break
        except Exception as e:
            last_error = e
            tprint(f"  WARN  {label} — {provider_name} failed: {e}")
            # Remove bad/partial file before trying next provider
            if dest.exists():
                dest.unlink(missing_ok=True)
            continue

    time.sleep(RATE_DELAY)

    if used_provider:
        tprint(f"  OK    {label} → via {used_provider}")
        with _progress_lock:
            _progress.setdefault("generated", []).append(scene_id)
            _provider_stats[used_provider] = _provider_stats.get(used_provider, 0) + 1
            _save_progress()
        return {
            "scene_id": scene_id,
            "status": "ok",
            "provider": used_provider,
            "path": str(dest),
            "timestamp": str(datetime.now()),
        }
    else:
        tprint(f"  FAIL  {label} — all providers failed. Last: {last_error}")
        with _progress_lock:
            _progress.setdefault("failed", []).append(scene_id)
            _save_progress()
        return {
            "scene_id": scene_id,
            "status": "failed",
            "error": str(last_error),
            "path": str(dest),
        }


# ── Progress persistence ──────────────────────────────────────────────────────

def _load_progress() -> dict:
    if PROGRESS_LOG.exists():
        with open(PROGRESS_LOG) as f:
            return json.load(f)
    return {
        "generated": [],
        "failed": [],
        "provider_stats": {},
        "started": str(datetime.now()),
        "last_updated": "",
    }


def _save_progress() -> None:
    """Must be called with _progress_lock held."""
    PROGRESS_LOG.parent.mkdir(parents=True, exist_ok=True)
    _progress["provider_stats"] = _provider_stats.copy()
    _progress["last_updated"] = str(datetime.now())
    with open(PROGRESS_LOG, "w") as f:
        json.dump(_progress, f, indent=2)


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    global _total, _progress, _provider_stats

    parser = argparse.ArgumentParser(
        description="Blazing Tails — parallel batch image generator (6-provider chain)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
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
        help="Only generate scenes for this edition slug (e.g. pearls-vol1)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print prompts and output paths without downloading",
    )
    parser.add_argument(
        "--provider",
        choices=PROVIDER_NAMES,
        default=None,
        dest="provider",
        help="Force a specific provider (skips fallback chain)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip images already in progress log (default behaviour also skips existing files)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only generate the first N images (useful for testing)",
    )
    args = parser.parse_args()

    # Load scenes
    if not args.scenes_file.exists():
        print(f"ERROR: scenes file not found: {args.scenes_file}")
        raise SystemExit(1)

    with open(args.scenes_file) as f:
        data = json.load(f)
    scenes: list[dict] = data["scenes"]

    # Filter by edition
    if args.edition:
        scenes = [s for s in scenes if s.get("edition") == args.edition]
        if not scenes:
            print(f"ERROR: no scenes found for edition '{args.edition}'")
            raise SystemExit(1)

    # Apply limit
    if args.limit:
        scenes = scenes[: args.limit]

    _total = len(scenes)
    _progress = _load_progress()
    _provider_stats = _progress.get("provider_stats", {})

    # Resume: remove already-logged generated scenes from queue
    if args.resume:
        already_done = set(_progress.get("generated", []))
        scenes = [s for s in scenes if s["scene_id"] not in already_done]
        skipped_by_log = _total - len(scenes)
    else:
        skipped_by_log = 0

    print("Blazing Tails Batch Generator")
    print(f"  Scenes file : {args.scenes_file}")
    print(f"  Total scenes: {_total}")
    if skipped_by_log:
        print(f"  Skipped(log): {skipped_by_log}")
    print(f"  To generate : {len(scenes)}")
    print(f"  Workers     : {args.workers}")
    print(f"  Output dir  : {args.output_dir}")
    if args.edition:
        print(f"  Edition     : {args.edition}")
    if args.provider:
        print(f"  Provider    : {args.provider} (forced)")
    else:
        print(f"  Providers   : {' → '.join(PROVIDER_NAMES)} (auto-fallback)")
    if args.dry_run:
        print(f"  DRY RUN     : no images will be downloaded")
    if args.limit:
        print(f"  Limit       : {args.limit}")
    print()

    if not scenes:
        print("Nothing to do — all scenes already generated.")
        return

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                generate_image,
                scene,
                args.output_dir,
                args.dry_run,
                args.provider,
            ): scene
            for scene in scenes
        }
        for future in as_completed(futures):
            scene = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                tprint(f"  FATAL {scene['scene_id']}: {e}")
                results.append({
                    "scene_id": scene["scene_id"],
                    "status": "error",
                    "error": str(e),
                })

    # Summary
    ok      = sum(1 for r in results if r["status"] == "ok")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    failed  = sum(1 for r in results if r["status"] in ("failed", "error"))
    dry     = sum(1 for r in results if r["status"] == "dry-run")

    print()
    print("Done.")
    print(f"  Generated  : {ok}")
    print(f"  Skipped    : {skipped}")
    print(f"  Dry-run    : {dry}")
    print(f"  Failed     : {failed}")

    if _provider_stats:
        print()
        print("Provider breakdown:")
        for name in PROVIDER_NAMES:
            count = _provider_stats.get(name, 0)
            if count:
                print(f"  {name:<14}: {count}")

    if failed:
        print(f"\n  Check {PROGRESS_LOG} for failed scene IDs")


if __name__ == "__main__":
    main()
