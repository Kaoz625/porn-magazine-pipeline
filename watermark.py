"""
watermark.py — Embed synthetic metadata in every output image.

EXIF UserComment embeds disclosure metadata per NY AI Transparency Act.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SYNTHETIC_METADATA = {
    "synthetic": True,
    "pipeline": "porn-magazine-pipeline",
    "all_characters_adult": True,
    "ai_disclosure": "AI-generated fictional adult content. All characters are fictional adults created by AI. Not based on any real person.",
    "ny_ai_transparency_act": "compliant",
    "min_age": 25,
    "max_age": 45,
}


def watermark(image_path: str) -> None:
    """
    Embed synthetic metadata into image EXIF UserComment.

    Sets:
        - EXIF UserComment: JSON blob with synthetic/disclosure metadata
        - EXIF ImageDescription: human-readable disclosure

    Works with JPEG files. Skips silently for stub/non-existent files.

    Args:
        image_path: Absolute path to the image file.

    Raises:
        ImportError: If piexif or Pillow not installed.
    """
    path = Path(image_path)

    # Skip stub files (dry-run mode)
    if not path.exists():
        logger.debug("watermark: skipping non-existent file (dry-run stub): %s", image_path)
        return

    if path.suffix.lower() not in {".jpg", ".jpeg"}:
        logger.warning("watermark: only JPEG supported, skipping: %s", image_path)
        return

    try:
        import piexif  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError as exc:
        raise ImportError(
            "piexif and Pillow required for watermarking. "
            "Run: pip install piexif Pillow"
        ) from exc

    try:
        img = Image.open(image_path)

        # Load existing EXIF or start fresh
        try:
            exif_dict = piexif.load(img.info.get("exif", b""))
        except Exception:  # noqa: BLE001
            exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}

        # UserComment format: 8-byte charset prefix + UTF-16 encoded comment
        metadata_json = json.dumps(SYNTHETIC_METADATA, separators=(",", ":"))
        # piexif.helper removed in newer versions — encode manually
        # UserComment EXIF format: 8-byte charset prefix + content
        user_comment = b"UNICODE\x00" + metadata_json.encode("utf-16-le")
        exif_dict["Exif"][piexif.ExifIFD.UserComment] = user_comment

        # ImageDescription — human readable
        exif_dict["0th"][piexif.ImageIFD.ImageDescription] = (
            "AI-generated fictional adult content. "
            "All characters are fictional adults created by AI. "
            "18+ only."
        ).encode("utf-8")

        # Software tag
        exif_dict["0th"][piexif.ImageIFD.Software] = b"porn-magazine-pipeline"

        exif_bytes = piexif.dump(exif_dict)
        img.save(image_path, exif=exif_bytes, quality=95)
        logger.info("watermark: metadata embedded in %s", image_path)

    except Exception as exc:  # noqa: BLE001
        logger.error("watermark: failed for %s — %s", image_path, exc)
        raise


def read_watermark(image_path: str) -> dict:
    """
    Read synthetic metadata from an image's EXIF UserComment.

    Args:
        image_path: Path to the image.

    Returns:
        dict: Parsed metadata, or empty dict if not found.
    """
    try:
        import piexif  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError:
        return {}

    path = Path(image_path)
    if not path.exists():
        return {}

    try:
        img = Image.open(image_path)
        exif_dict = piexif.load(img.info.get("exif", b""))
        raw = exif_dict["Exif"].get(piexif.ExifIFD.UserComment, b"")
        if raw:
            # piexif.helper removed in newer versions — decode manually
            # Strip 8-byte charset prefix, then decode UTF-16-LE
            payload = raw[8:]
            comment = payload.decode("utf-16-le") if raw[:8] == b"UNICODE\x00" else payload.decode("ascii", errors="ignore")
            return json.loads(comment)
    except Exception as exc:  # noqa: BLE001
        logger.debug("read_watermark: could not read metadata from %s — %s", image_path, exc)

    return {}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("watermark.py — module ready")
    print("SYNTHETIC_METADATA:", json.dumps(SYNTHETIC_METADATA, indent=2))
    print("Use watermark(image_path) to embed metadata into any JPEG.")
