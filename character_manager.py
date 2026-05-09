"""
character_manager.py — Manage recurring AI adult characters.

All characters are fictional adults (age 25-45). Every profile includes
NY AI Transparency Act disclosure metadata.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from safety_check import safety_check

logger = logging.getLogger(__name__)

# Characters are stored relative to the pipeline root
CHARACTERS_DIR = Path(__file__).parent / "characters"

NY_AI_DISCLOSURE = (
    "AI-generated content. All characters are fictional adults created by AI. "
    "18+ only. Not based on any real person."
)

SHOOT_TYPES = ["editorial", "boudoir", "glamour", "artistic_nude", "explicit"]


def _get_character_dir(name: str) -> Path:
    """Return (and create) the directory for a named character."""
    char_dir = CHARACTERS_DIR / name
    char_dir.mkdir(parents=True, exist_ok=True)
    return char_dir


def _validate_description(description: str) -> None:
    """
    Validate that a character description meets mandatory requirements:
    - Must include explicit adult descriptor
    - Must pass safety_check()
    """
    required_phrases = ["adult woman", "adult man", "mature woman", "mature man"]
    desc_lower = description.lower()
    if not any(phrase in desc_lower for phrase in required_phrases):
        raise ValueError(
            "Character description MUST include an explicit adult descriptor: "
            "'adult woman', 'adult man', 'mature woman', or 'mature man'. "
            f"Got: {description!r}"
        )
    safety_check(description)


def create_character(name: str, description: str, age: int = 28) -> dict:
    """
    Create a new AI adult character profile.

    description MUST include: "adult woman/man", age (25-45), physical features.
    Auto-adds NY AI Transparency Act disclosure to profile.
    Saves to characters/{name}/profile.json.

    In production (FAL_KEY set): generates 4 reference images via fal.ai IP-Adapter.
    Without FAL_KEY: saves stub image paths (dry-run mode).

    Args:
        name: Character's display name (e.g., "Nova").
        description: Physical description. Must include adult descriptor + age.
        age: Character's age. Must be 25-45.

    Returns:
        dict: Character profile with all metadata.

    Raises:
        ValueError: If description fails safety checks or age is out of range.
    """
    if not (25 <= age <= 45):
        raise ValueError(
            f"Character age {age} is outside allowed range 25-45."
        )

    # Safety first — always
    _validate_description(description)

    char_dir = _get_character_dir(name)
    profile_path = char_dir / "profile.json"

    fal_key = os.environ.get("FAL_KEY")
    reference_images = []

    if fal_key:
        reference_images = _generate_reference_images(
            name=name, description=description, char_dir=char_dir
        )
    else:
        logger.warning(
            "FAL_KEY not set — running in dry-run mode. "
            "No images will be generated for character '%s'.", name
        )
        reference_images = [
            str(char_dir / f"ref_{i:02d}_STUB.jpg") for i in range(1, 5)
        ]

    profile = {
        "name": name,
        "description": description,
        "age": age,
        "all_characters_are_adult": True,
        "ny_ai_disclosure": NY_AI_DISCLOSURE,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "pipeline": "porn-magazine-pipeline",
        "synthetic": True,
        "reference_images": reference_images,
        "dry_run": fal_key is None,
    }

    with open(profile_path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)

    logger.info("Character '%s' created at %s", name, profile_path)
    return profile


def _generate_reference_images(
    name: str, description: str, char_dir: Path
) -> list[str]:
    """
    Generate 4 reference images via fal.ai IP-Adapter (face-consistency-pipeline).
    Only called when FAL_KEY is set.
    """
    try:
        import fal_client  # type: ignore
    except ImportError:
        logger.error("fal-client not installed. Run: pip install fal-client")
        return []

    poses = [
        "portrait, neutral expression, soft studio lighting",
        "three-quarter view, slight smile, natural light",
        "profile view, contemplative, dramatic side lighting",
        "close-up, direct gaze, high-fashion editorial",
    ]

    image_paths = []
    for i, pose in enumerate(poses, start=1):
        prompt = f"{description}, {pose}, professional photography, high quality"
        safety_check(prompt)  # double-check every prompt

        try:
            result = fal_client.subscribe(
                "fal-ai/flux/dev",
                arguments={
                    "prompt": prompt,
                    "image_size": "portrait_4_3",
                    "num_inference_steps": 28,
                    "guidance_scale": 3.5,
                    "num_images": 1,
                    "safety_tolerance": "2",
                },
            )
            image_url = result["images"][0]["url"]
            # Download and save
            import requests

            img_path = char_dir / f"ref_{i:02d}.jpg"
            resp = requests.get(image_url, timeout=60)
            resp.raise_for_status()
            with open(img_path, "wb") as f:
                f.write(resp.content)

            # Watermark immediately after saving
            from watermark import watermark
            watermark(str(img_path))

            image_paths.append(str(img_path))
            logger.info("Generated reference image %d for '%s'", i, name)

        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to generate image %d for '%s': %s", i, name, exc)

    return image_paths


def load_character(name: str) -> dict:
    """
    Load a character profile from disk.

    Args:
        name: Character name.

    Returns:
        dict: Character profile.

    Raises:
        FileNotFoundError: If character does not exist.
    """
    profile_path = CHARACTERS_DIR / name / "profile.json"
    if not profile_path.exists():
        raise FileNotFoundError(
            f"Character '{name}' not found. "
            f"Run: python main.py character create --name {name!r} ..."
        )
    with open(profile_path, encoding="utf-8") as f:
        return json.load(f)


def list_characters() -> list[str]:
    """Return names of all created characters."""
    if not CHARACTERS_DIR.exists():
        return []
    return [
        d.name
        for d in CHARACTERS_DIR.iterdir()
        if d.is_dir() and (d / "profile.json").exists()
    ]


def delete_character(name: str) -> None:
    """
    Delete a character and all associated files.

    Args:
        name: Character name to delete.
    """
    import shutil

    char_dir = CHARACTERS_DIR / name
    if not char_dir.exists():
        raise FileNotFoundError(f"Character '{name}' not found.")
    shutil.rmtree(char_dir)
    logger.info("Character '%s' deleted.", name)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("character_manager.py — dry-run test")
    profile = create_character(
        name="Nova",
        description="adult woman, age 28, dark hair, brown eyes, athletic build",
        age=28,
    )
    print(json.dumps(profile, indent=2))
