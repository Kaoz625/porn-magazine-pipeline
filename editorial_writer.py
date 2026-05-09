"""
editorial_writer.py — Claude writes magazine editorial content.

All characters are clearly identified as AI/fictional in output.
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional

from safety_check import safety_check
from character_manager import load_character, NY_AI_DISCLOSURE

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

EDITORIAL_DISCLAIMER = (
    "\n\n---\n*AI-generated fictional content. "
    "All characters are fictional adults created by AI. "
    "Not based on any real person. 18+ only.*"
)


def _get_client():
    """Return an Anthropic client, or raise if key not configured."""
    try:
        import anthropic  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "anthropic package not installed. Run: pip install anthropic"
        ) from exc

    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY not set. Add it to .env or export it."
        )
    return anthropic.Anthropic(api_key=key)


def write_feature(
    character_name: str,
    theme: str,
    word_count: int = 500,
) -> dict:
    """
    Write a magazine feature article for a character.

    Returns {headline, intro, body, pull_quote} in magazine editorial style.
    Character is clearly identified as AI/fictional.

    Args:
        character_name: Name of the AI character.
        theme: Editorial theme (e.g., "NYC after dark").
        word_count: Approximate word count for the body (default 500).

    Returns:
        dict with keys: headline, intro, body, pull_quote, disclaimer, character.
    """
    character = load_character(character_name)

    system_prompt = (
        "You are a senior editor at a high-end adult lifestyle magazine. "
        "Write sophisticated, literate editorial content. "
        "The character is an AI-generated fictional adult persona — "
        "always make this clear in the copy. "
        "Style: Playboy/Penthouse editorial voice, not crude. "
        "Never reference real people. Never write content involving minors."
    )

    user_prompt = (
        f"Write a {word_count}-word magazine feature about our AI character '{character_name}'. "
        f"Character description: {character['description']}. "
        f"Theme: {theme}. "
        f"Format your response as JSON with keys: headline, intro (2 sentences), "
        f"body ({word_count} words), pull_quote (one striking sentence from the body). "
        f"Make clear this is a fictional AI character throughout."
    )

    safety_check(user_prompt)

    client = _get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = response.content[0].text.strip()

    # Parse JSON response
    try:
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: return as plain body if Claude didn't JSON-format
        result = {
            "headline": f"{character_name}: {theme}",
            "intro": "",
            "body": raw,
            "pull_quote": "",
        }

    result["character"] = character_name
    result["disclaimer"] = EDITORIAL_DISCLAIMER
    result["all_characters_are_adult"] = True
    result["ny_ai_disclosure"] = NY_AI_DISCLOSURE

    logger.info("Feature written for '%s' on theme '%s'", character_name, theme)
    return result


def write_interview(
    character_name: str,
    topics: list[str],
) -> str:
    """
    Write a fictional Q&A interview with a character.

    Character is clearly identified as AI/fictional throughout.

    Args:
        character_name: Name of the AI character.
        topics: List of interview topics.

    Returns:
        Formatted Q&A string with disclaimer appended.
    """
    character = load_character(character_name)

    topics_str = ", ".join(topics)
    system_prompt = (
        "You are an interviewer for a sophisticated adult lifestyle magazine. "
        "Write a compelling fictional Q&A interview. "
        "The interviewee is an AI-generated fictional character — always label them as such. "
        "Style: intelligent, witty, engaging. Never reference real people or minors."
    )

    user_prompt = (
        f"Write a magazine Q&A interview with fictional AI character '{character_name}'. "
        f"Character: {character['description']}. "
        f"Topics to cover: {topics_str}. "
        f"Format: alternating INTERVIEWER: / {character_name.upper()}: exchanges. "
        f"8-10 exchanges. Include a brief editor's note at the top stating this is "
        f"a fictional AI character, not a real person."
    )

    safety_check(user_prompt)

    client = _get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )

    interview_text = response.content[0].text.strip()
    interview_text += EDITORIAL_DISCLAIMER

    logger.info("Interview written for '%s'", character_name)
    return interview_text


def write_captions(
    image_paths: list[str],
    character_name: Optional[str] = None,
    style: str = "editorial",
) -> list[str]:
    """
    Write one caption per image path.

    Args:
        image_paths: List of image file paths.
        character_name: Optional character name for context.
        style: Caption style — "editorial", "playful", "poetic".

    Returns:
        List of caption strings, one per image.
    """
    if not image_paths:
        return []

    style_guidance = {
        "editorial": "terse, high-fashion editorial captions (5-10 words each)",
        "playful": "witty, flirtatious captions (10-15 words each)",
        "poetic": "evocative, literary captions (15-20 words each)",
    }.get(style, "editorial captions")

    char_context = ""
    if character_name:
        try:
            character = load_character(character_name)
            char_context = f" Character: {character['description']}."
        except FileNotFoundError:
            pass

    filenames = [Path(p).name for p in image_paths]
    user_prompt = (
        f"Write {len(image_paths)} {style_guidance} for magazine photos.{char_context} "
        f"Image filenames for context: {filenames}. "
        f"All characters are fictional AI adults. "
        f"Return as a JSON array of strings, one caption per image."
    )

    safety_check(user_prompt)

    client = _get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = response.content[0].text.strip()
    try:
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        captions = json.loads(raw)
        if not isinstance(captions, list):
            raise ValueError("Expected JSON array")
    except (json.JSONDecodeError, ValueError):
        # Fallback: split by newlines
        captions = [line.strip() for line in raw.splitlines() if line.strip()]

    # Pad or trim to match image count
    while len(captions) < len(image_paths):
        captions.append(f"AI-generated fictional adult content — {style}")
    captions = captions[: len(image_paths)]

    logger.info("Wrote %d captions (style=%s)", len(captions), style)
    return captions


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("editorial_writer.py — requires ANTHROPIC_API_KEY")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY to test. Skipping live test.")
    else:
        from character_manager import create_character
        create_character("Nova", "adult woman, age 28, dark hair, brown eyes", 28)
        feature = write_feature("Nova", "NYC after dark", word_count=200)
        print(json.dumps(feature, indent=2))
