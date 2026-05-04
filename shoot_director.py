"""
shoot_director.py — Direct photo shoots for AI adult characters.

All prompts call safety_check() before any generation.
Explicit shoots require --explicit flag in CLI.
"""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from safety_check import safety_check
from character_manager import load_character, CHARACTERS_DIR, NY_AI_DISCLOSURE

logger = logging.getLogger(__name__)

SHOOT_TYPES = ["editorial", "boudoir", "glamour", "artistic_nude", "explicit"]

# Per-shoot-type prompt style guidance
SHOOT_STYLE_PROMPTS = {
    "editorial": "editorial fashion photography, high-end magazine, dramatic lighting, fully clothed",
    "boudoir": "intimate boudoir photography, soft candlelight, lingerie, tasteful sensual",
    "glamour": "glamour photography, Hollywood lighting, elegant, sophisticated styling",
    "artistic_nude": "fine art nude photography, artistic composition, museum quality, tasteful",
    "explicit": "professional adult content, studio lighting, high production value",
}

# Default scene locations per shoot type
DEFAULT_LOCATIONS = {
    "editorial": ["rooftop NYC", "art gallery", "luxury penthouse", "fashion studio"],
    "boudoir": ["bedroom suite", "private dressing room", "sunlit loft", "boutique hotel"],
    "glamour": ["film set", "Hollywood studio", "rooftop pool", "grand ballroom"],
    "artistic_nude": ["artist's studio", "gallery space", "natural light studio", "minimalist loft"],
    "explicit": ["professional adult studio", "luxury bedroom set", "private suite"],
}


def _build_scene_prompt(
    character: dict,
    shoot_type: str,
    location: str,
    scene_index: int,
) -> str:
    """
    Build a fully-formed, safe prompt for a single scene.
    Always includes character's adult descriptors.
    Always calls safety_check() before returning.
    """
    name = character["name"]
    description = character["description"]
    age = character["age"]
    style_guidance = SHOOT_STYLE_PROMPTS[shoot_type]

    prompt = (
        f"adult woman, age {age}, {description}, "
        f"{style_guidance}, {location}, "
        f"scene {scene_index}, professional photography, "
        f"high resolution, magazine quality"
    )

    safety_check(prompt)  # MANDATORY — raises ValueError if blocked
    return prompt


def direct_shoot(
    character_name: str,
    shoot_type: str,
    scene_count: int = 10,
    locations: Optional[list[str]] = None,
    explicit: bool = False,
) -> list[str]:
    """
    Direct a photo shoot for a character.

    safety_check() is called on every prompt. Explicit shoots require
    explicit=True or the --explicit CLI flag.

    Args:
        character_name: Name of the character to shoot.
        shoot_type: One of SHOOT_TYPES.
        scene_count: Number of scenes to generate (default 10).
        locations: Optional list of location descriptions.
        explicit: Must be True for shoot_type="explicit".

    Returns:
        list[str]: Paths to generated (or stub) image files.

    Raises:
        ValueError: If shoot_type is invalid, explicit guard not passed,
                    or any prompt fails safety_check.
        FileNotFoundError: If character does not exist.
    """
    if shoot_type not in SHOOT_TYPES:
        raise ValueError(
            f"Invalid shoot_type '{shoot_type}'. "
            f"Must be one of: {SHOOT_TYPES}"
        )

    if shoot_type == "explicit" and not explicit:
        raise ValueError(
            "Explicit shoot requires --explicit flag. "
            "Pass explicit=True to direct_shoot() or use --explicit in CLI."
        )

    character = load_character(character_name)

    # Verify adult metadata present
    if not character.get("all_characters_are_adult"):
        raise ValueError(
            f"Character '{character_name}' missing adult verification metadata. "
            "Re-create character with character_manager.create_character()."
        )

    if locations is None:
        locations = DEFAULT_LOCATIONS.get(shoot_type, ["professional studio"])

    # Create output directory for this shoot
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    shoot_dir = CHARACTERS_DIR / character_name / f"{shoot_type}_{timestamp}"
    shoot_dir.mkdir(parents=True, exist_ok=True)

    image_paths = []

    for i in range(1, scene_count + 1):
        location = locations[(i - 1) % len(locations)]
        prompt = _build_scene_prompt(
            character=character,
            shoot_type=shoot_type,
            location=location,
            scene_index=i,
        )
        img_path = _generate_image(prompt=prompt, shoot_dir=shoot_dir, scene_index=i)
        image_paths.append(img_path)
        logger.info("Scene %d/%d: %s", i, scene_count, img_path)

    _save_shoot_manifest(
        shoot_dir=shoot_dir,
        character=character,
        shoot_type=shoot_type,
        image_paths=image_paths,
        dry_run=False,
    )

    return image_paths


# ── Provider chain (free-first, paid-last) ────────────────────────────────────
# Add new free providers here. Each must accept (prompt, path) and raise on failure.

def _try_pollinations(prompt: str, img_path: Path) -> None:
    """Pollinations.ai — free, no key, Flux model."""
    import urllib.parse
    import urllib.request
    encoded = urllib.parse.quote(prompt)
    url = (f"https://image.pollinations.ai/prompt/{encoded}"
           f"?width=1280&height=720&model=flux&nologo=true&enhance=false")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        img_path.write_bytes(resp.read())


def _try_huggingface(prompt: str, img_path: Path) -> None:
    """Hugging Face Inference API — free tier (HF_TOKEN optional, works without for many models)."""
    import urllib.request
    import json as _json
    hf_token = os.environ.get("HF_TOKEN", "")
    # SDXL-Turbo: fast, high quality, free tier
    api_url = "https://api-inference.huggingface.co/models/stabilityai/sdxl-turbo"
    headers = {"Content-Type": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"
    body = _json.dumps({"inputs": prompt, "parameters": {"num_inference_steps": 4}}).encode()
    req = urllib.request.Request(api_url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = resp.read()
    if len(data) < 1000:
        raise RuntimeError(f"HuggingFace returned unexpectedly small response ({len(data)} bytes) — likely rate-limited")
    img_path.write_bytes(data)


def _try_prodia(prompt: str, img_path: Path) -> None:
    """Prodia.com — free tier, no key required for SD models."""
    import urllib.request
    import urllib.parse
    import json as _json
    import time
    params = urllib.parse.urlencode({
        "model": "sdxl",
        "prompt": prompt,
        "negative_prompt": "underage, minor, ugly, blurry",
        "steps": 20,
        "cfg_scale": 7,
        "width": 1024,
        "height": 576,
    })
    gen_url = f"https://api.prodia.com/v1/sdxl/generate?{params}"
    req = urllib.request.Request(gen_url, headers={"accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        job = _json.loads(r.read())
    job_id = job.get("job")
    if not job_id:
        raise RuntimeError(f"Prodia: no job ID in response: {job}")
    # Poll for result
    for _ in range(30):
        time.sleep(3)
        status_req = urllib.request.Request(
            f"https://api.prodia.com/v1/job/{job_id}",
            headers={"accept": "application/json"},
        )
        with urllib.request.urlopen(status_req, timeout=15) as r:
            status = _json.loads(r.read())
        if status.get("status") == "succeeded":
            img_url = status["imageUrl"]
            dl_req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(dl_req, timeout=60) as r:
                img_path.write_bytes(r.read())
            return
        if status.get("status") == "failed":
            raise RuntimeError("Prodia job failed")
    raise RuntimeError("Prodia job timed out")


def _try_fal(prompt: str, img_path: Path) -> None:
    """fal.ai — paid, used only if FAL_KEY is set and has balance."""
    fal_key = os.environ.get("FAL_KEY")
    if not fal_key:
        raise RuntimeError("FAL_KEY not set")
    import fal_client  # type: ignore
    import requests as _requests
    result = fal_client.subscribe(
        "fal-ai/flux/dev",
        arguments={
            "prompt": prompt,
            "image_size": "landscape_16_9",
            "num_inference_steps": 28,
            "guidance_scale": 3.5,
            "num_images": 1,
            "safety_tolerance": "2",
        },
    )
    image_url = result["images"][0]["url"]
    resp = _requests.get(image_url, timeout=60)
    resp.raise_for_status()
    img_path.write_bytes(resp.content)


# Provider chain — tried in order, first success wins
PROVIDERS = [
    ("pollinations", _try_pollinations),
    ("huggingface",  _try_huggingface),
    ("prodia",       _try_prodia),
    ("fal",          _try_fal),
]


def _generate_image(prompt: str, shoot_dir: Path, scene_index: int) -> str:
    """Try each provider in order until one succeeds. Free providers first."""
    img_path = shoot_dir / f"scene_{scene_index:03d}.jpg"
    for name, fn in PROVIDERS:
        try:
            fn(prompt, img_path)
            logger.info("scene %d — generated via %s", scene_index, name)
            from watermark import watermark
            watermark(str(img_path))
            return str(img_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("scene %d — %s failed: %s — trying next provider", scene_index, name, exc)
    logger.error("scene %d — all providers failed", scene_index)
    return str(shoot_dir / f"scene_{scene_index:03d}_FAILED.jpg")


def _save_shoot_manifest(
    shoot_dir: Path,
    character: dict,
    shoot_type: str,
    image_paths: list[str],
    dry_run: bool,
) -> None:
    """Save a JSON manifest for the shoot."""
    import json

    manifest = {
        "character": character["name"],
        "shoot_type": shoot_type,
        "scene_count": len(image_paths),
        "image_paths": image_paths,
        "all_characters_are_adult": True,
        "ny_ai_disclosure": NY_AI_DISCLOSURE,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "dry_run": dry_run,
    }
    manifest_path = shoot_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    logger.info("Shoot manifest saved: %s", manifest_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("shoot_director.py — dry-run test (no FAL_KEY needed)")
    # Create a test character first if needed
    from character_manager import create_character
    create_character(
        name="TestCharacter",
        description="adult woman, age 30, auburn hair, green eyes",
        age=30,
    )
    paths = direct_shoot(
        character_name="TestCharacter",
        shoot_type="editorial",
        scene_count=3,
    )
    print(f"Generated {len(paths)} scene stubs:")
    for p in paths:
        print(f"  {p}")
