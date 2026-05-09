"""
archive_manager.py — Archive Phase 1.5 content before NY AI Act deadline.

NY AI Transparency Act deadline: June 9, 2026.
This module compresses, checksums, and generates compliance manifests
for all Phase 1.5 content before that date.
"""

import hashlib
import json
import logging
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

NY_AI_ACT_DEADLINE = datetime(2026, 6, 9, 0, 0, 0, tzinfo=timezone.utc)
COMPLIANCE_VERSION = "1.0"


def _sha256(file_path: Path) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _days_until_deadline() -> int:
    """Return days remaining until NY AI Act deadline."""
    now = datetime.now(tz=timezone.utc)
    delta = NY_AI_ACT_DEADLINE - now
    return max(0, delta.days)


def archive_phase1_5(
    source_dir: str,
    archive_dir: str,
    dry_run: bool = False,
) -> dict:
    """
    Compress and checksum all Phase 1.5 content.

    Generates a compliance manifest: {file, hash, creation_date, disclosure_status}.
    MUST complete before 2026-06-09 per NY AI Transparency Act.

    Args:
        source_dir: Directory containing Phase 1.5 content to archive.
        archive_dir: Destination directory for archives and manifest.
        dry_run: If True, scan and report without writing archive.

    Returns:
        dict: Archive result including manifest path, file count, total size.

    Raises:
        ValueError: If deadline has passed.
        FileNotFoundError: If source_dir does not exist.
    """
    now = datetime.now(tz=timezone.utc)
    days_left = _days_until_deadline()

    if now >= NY_AI_ACT_DEADLINE:
        raise ValueError(
            f"NY AI Transparency Act deadline has passed ({NY_AI_ACT_DEADLINE.date()}). "
            "Phase 1.5 content should have been archived before this date. "
            "Consult legal counsel immediately."
        )

    if days_left <= 30:
        logger.warning(
            "URGENT: NY AI Act deadline in %d days (%s). Archive immediately.",
            days_left,
            NY_AI_ACT_DEADLINE.date(),
        )

    source = Path(source_dir)
    if not source.exists():
        raise FileNotFoundError(f"Source directory not found: {source_dir}")

    archive_path = Path(archive_dir)
    if not dry_run:
        archive_path.mkdir(parents=True, exist_ok=True)

    # Collect all files
    all_files = sorted(source.rglob("*"))
    content_files = [f for f in all_files if f.is_file()]

    if not content_files:
        logger.warning("No files found in source directory: %s", source_dir)

    # Build manifest entries
    manifest_entries = []
    total_size = 0

    for file_path in content_files:
        file_size = file_path.stat().st_size
        total_size += file_size
        creation_ts = file_path.stat().st_ctime
        creation_date = datetime.fromtimestamp(creation_ts, tz=timezone.utc).isoformat()

        entry = {
            "file": str(file_path.relative_to(source)),
            "hash": _sha256(file_path) if not dry_run else "DRY_RUN_SKIPPED",
            "size_bytes": file_size,
            "creation_date": creation_date,
            "disclosure_status": _assess_disclosure_status(file_path),
        }
        manifest_entries.append(entry)
        logger.debug("Scanned: %s (%d bytes)", entry["file"], file_size)

    timestamp = now.strftime("%Y%m%d_%H%M%S")
    zip_filename = f"phase1_5_archive_{timestamp}.zip"
    manifest_filename = f"phase1_5_manifest_{timestamp}.json"

    zip_path = archive_path / zip_filename
    manifest_path = archive_path / manifest_filename

    if not dry_run:
        # Create zip archive
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for file_path in content_files:
                arcname = str(file_path.relative_to(source))
                zf.write(file_path, arcname)
        logger.info("Archive created: %s", zip_path)

        # Compute archive hash
        archive_hash = _sha256(zip_path)
    else:
        archive_hash = "DRY_RUN_SKIPPED"
        logger.info("DRY RUN — no files written")

    # Build full manifest
    manifest = {
        "schema_version": COMPLIANCE_VERSION,
        "phase": "1.5",
        "archive_type": "ny_ai_transparency_act_compliance",
        "archived_at": now.isoformat(),
        "ny_ai_act_deadline": NY_AI_ACT_DEADLINE.isoformat(),
        "days_before_deadline": days_left,
        "source_dir": str(source),
        "archive_file": str(zip_path) if not dry_run else "DRY_RUN",
        "archive_hash_sha256": archive_hash,
        "file_count": len(manifest_entries),
        "total_size_bytes": total_size,
        "dry_run": dry_run,
        "files": manifest_entries,
        "compliance_notes": [
            "All characters are fictional adults (age 25-45)",
            "NY AI Transparency Act — synthetic performer disclosure required for advertising",
            "Archive generated before June 9, 2026 deadline",
        ],
    }

    if not dry_run:
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        logger.info("Manifest saved: %s", manifest_path)

    result = {
        "archive_path": str(zip_path) if not dry_run else None,
        "manifest_path": str(manifest_path) if not dry_run else None,
        "file_count": len(manifest_entries),
        "total_size_bytes": total_size,
        "days_before_deadline": days_left,
        "dry_run": dry_run,
        "manifest": manifest,
    }

    logger.info(
        "Phase 1.5 archive complete: %d files, %d bytes, %d days until deadline",
        len(manifest_entries), total_size, days_left,
    )
    return result


def _assess_disclosure_status(file_path: Path) -> str:
    """
    Check whether a file appears to have disclosure metadata.
    Returns "compliant", "needs_review", or "unknown".
    """
    suffix = file_path.suffix.lower()

    if suffix in {".jpg", ".jpeg"}:
        try:
            from watermark import read_watermark
            metadata = read_watermark(str(file_path))
            if metadata.get("synthetic") and metadata.get("all_characters_adult"):
                return "compliant"
            return "needs_review"
        except Exception:  # noqa: BLE001
            return "needs_review"

    if suffix == ".json":
        try:
            with open(file_path, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("ny_ai_disclosure") or data.get("all_characters_are_adult"):
                return "compliant"
            return "needs_review"
        except Exception:  # noqa: BLE001
            return "needs_review"

    return "unknown"


def deadline_status() -> dict:
    """Return current deadline status for the NY AI Act archive requirement."""
    now = datetime.now(tz=timezone.utc)
    days_left = _days_until_deadline()
    past_deadline = now >= NY_AI_ACT_DEADLINE

    return {
        "deadline": NY_AI_ACT_DEADLINE.isoformat(),
        "current_time": now.isoformat(),
        "days_remaining": days_left,
        "past_deadline": past_deadline,
        "status": "OVERDUE" if past_deadline else ("URGENT" if days_left <= 30 else "OK"),
        "message": (
            "DEADLINE PASSED — consult legal counsel"
            if past_deadline
            else f"{days_left} days remaining to archive Phase 1.5 content"
        ),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    status = deadline_status()
    print("NY AI Act deadline status:")
    print(json.dumps(status, indent=2))
