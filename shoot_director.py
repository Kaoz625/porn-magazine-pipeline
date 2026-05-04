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

    fal_key = os.environ.get("FAL_KEY")
    image_paths = []

    for i in range(1, scene_count + 1):
        location = locations[(i - 1) % len(locations)]
        prompt = _build_scene_prompt(
            character=character,
            shoot_type=shoot_type,
            location=location,
            scene_index=i,
        )

        if fal_key:
            img_path = _generate_image(
                prompt=prompt,
                shoot_dir=shoot_dir,
                scene_index=i,
                shoot_type=shoot_type,
            )
        else:
            logger.warning(
                "FAL_KEY not set — dry-run mode. "
                "No image generated for scene %d.", i
            )
            img_path = str(shoot_dir / f"scene_{i:03d}_STUB.jpg")

        image_paths.append(img_path)
        logger.info("Scene %d/%d: %s", i, scene_count, img_path)

    # Save shoot manifest
    _save_shoot_manifest(
        shoot_dir=shoot_dir,
        character=character,
        shoot_type=shoot_type,
        image_paths=image_paths,
        dry_run=fal_key is None,
    )

    return image_paths


def _generate_image_pollinations(
    prompt: str,
    shoot_dir: Path,
    scene_index: int,
) -> str:
    """Fallback image generation via Pollinations.ai (free, no API key)."""
    import urllib.parse
    import urllib.request

    encoded = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&model=flux&nologo=true"
    img_path = shoot_dir / f"scene_{scene_index:03d}.jpg"

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        with open(img_path, "wb") as f:
            f.write(resp.read())

    from watermark import watermark
    watermark(str(img_path))
    return str(img_path)


def _generate_image(
    prompt: str,
    shoot_dir: Path,
    scene_index: int,
    shoot_type: str,
) -> str:
    """Generate image via fal.ai, falling back to Pollinations.ai on balance errors."""
    # Try fal.ai first
    try:
        import fal_client  # type: ignore
        import requests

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
        img_path = shoot_dir / f"scene_{scene_index:03d}.jpg"

        resp = requests.get(image_url, timeout=60)
        resp.raise_for_status()
        with open(img_path, "wb") as f:
            f.write(resp.content)

        from watermark import watermark
        watermark(str(img_path))
        return str(img_path)

    except Exception as fal_exc:  # noqa: BLE001
        err_str = str(fal_exc).lower()
        if "balance" in err_str or "403" in err_str or "locked" in err_str or "forbidden" in err_str:
            logger.warning("fal.ai balance exhausted — falling back to Pollinations.ai for scene %d", scene_index)
            try:
                return _generate_image_pollinations(prompt, shoot_dir, scene_index)
            except Exception as poll_exc:  # noqa: BLE001
                logger.error("Pollinations fallback also failed for scene %d: %s", scene_index, poll_exc)
        else:
            logger.error("Image generation failed for scene %d: %s", scene_index, fal_exc)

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
