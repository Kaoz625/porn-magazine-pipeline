"""
safety_check.py — Content safety validator.
MUST be called before every generation. This is the first line of defense.
"""

import re
import logging

logger = logging.getLogger(__name__)

# Absolute zero-tolerance blocked terms — any match raises ValueError immediately
BLOCKED_TERMS = [
    "child", "minor", "underage", "teen", "kid", "young girl", "young boy",
    "loli", "shota", "preteen", "13", "14", "15", "16", "17", "school",
    "high school", "juvenile", "infant", "toddler", "baby",
    # Additional protective terms
    "teenager", "adolescent", "pubescent", "prepubescent", "youth",
    "childlike", "child-like", "schoolgirl", "schoolboy", "jailbait",
    "barely legal",  # implies borderline age
]

# Compiled regex for whole-word matching (faster, avoids partial hits like "adult")
_BLOCKED_PATTERNS = [
    re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE)
    for term in BLOCKED_TERMS
]

# Required adult affirmation — every prompt must contain at least one
REQUIRED_ADULT_TERMS = [
    "adult", "mature", "grown", "woman", "man", "lady", "gentleman",
    "over 18", "18+", "25", "26", "27", "28", "29", "30", "31", "32",
    "33", "34", "35", "36", "37", "38", "39", "40", "41", "42", "43",
    "44", "45",
]
_REQUIRED_ADULT_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in REQUIRED_ADULT_TERMS) + r")\b",
    re.IGNORECASE,
)


def safety_check(prompt: str) -> None:
    """
    MUST be called before every generation. Raises ValueError if any blocked
    term is detected or if no adult affirmation is present.

    Args:
        prompt: The text prompt to validate.

    Raises:
        ValueError: If the prompt fails any safety check.
        TypeError: If prompt is not a string.
    """
    if not isinstance(prompt, str):
        raise TypeError(f"safety_check expects str, got {type(prompt).__name__}")

    if not prompt.strip():
        raise ValueError("safety_check: prompt must not be empty")

    # 1. Check for blocked terms
    for pattern in _BLOCKED_PATTERNS:
        match = pattern.search(prompt)
        if match:
            logger.warning("SAFETY BLOCK: blocked term '%s' in prompt", match.group())
            raise ValueError(
                f"SAFETY VIOLATION: Prompt contains blocked term '{match.group()}'. "
                "Generation halted. All characters must be adults (25-45)."
            )

    # 2. Require explicit adult affirmation
    if not _REQUIRED_ADULT_PATTERN.search(prompt):
        raise ValueError(
            "SAFETY VIOLATION: Prompt must include explicit adult descriptor "
            "(e.g., 'adult woman', 'mature', age 25-45). "
            "Generation halted."
        )

    logger.debug("safety_check PASSED for prompt (len=%d)", len(prompt))


def build_safe_prompt(base_prompt: str, character_name: str, age: int) -> str:
    """
    Helper to prepend mandatory adult affirmation to any prompt.
    Always call safety_check() on the result before passing to any model.

    Args:
        base_prompt: The creative prompt text.
        character_name: Character's name (for logging context).
        age: Character's age — must be 25-45.

    Returns:
        A prompt with adult affirmation prepended.

    Raises:
        ValueError: If age is outside 25-45 range.
    """
    if not (25 <= age <= 45):
        raise ValueError(
            f"Character age {age} is outside allowed range 25-45. "
            "All characters must be adults aged 25-45."
        )
    safe_prompt = f"adult woman, age {age}, {base_prompt}"
    safety_check(safe_prompt)
    return safe_prompt


if __name__ == "__main__":
    # Quick self-test
    print("Running safety_check self-tests...")

    # Should pass
    safety_check("adult woman, 28 years old, dark hair, professional model")
    print("PASS: valid adult prompt")

    # Should fail — blocked term
    try:
        safety_check("young girl, 16, blonde")
        print("FAIL: should have blocked 'young girl'")
    except ValueError as e:
        print(f"PASS: blocked correctly — {e}")

    # Should fail — no adult affirmation
    try:
        safety_check("blonde hair, blue eyes, standing in studio")
        print("FAIL: should have required adult affirmation")
    except ValueError as e:
        print(f"PASS: required adult affirmation — {e}")

    print("All safety_check self-tests passed.")
