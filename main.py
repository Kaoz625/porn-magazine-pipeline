"""
main.py — CLI entry point for porn-magazine-pipeline.

Usage:
    python main.py character create --name "Nova" --desc "adult woman, 28, dark hair"
    python main.py shoot --character Nova --type boudoir --count 10
    python main.py shoot --character Nova --type explicit --count 5 --explicit
    python main.py editorial --character Nova --theme "NYC after dark" --words 500
    python main.py issue --number 1 --characters Nova,Luna --cover outputs/Nova/001.jpg
    python main.py archive --phase 1.5
    python main.py status
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Load .env if present
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except ImportError:
    pass  # python-dotenv optional at startup


def _setup_logging() -> None:
    level = os.environ.get("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(levelname)s %(name)s: %(message)s",
    )


def cmd_character(args: argparse.Namespace) -> int:
    if args.character_cmd == "create":
        from character_manager import create_character
        if not args.name:
            print("ERROR: --name is required", file=sys.stderr)
            return 1
        if not args.desc:
            print("ERROR: --desc is required", file=sys.stderr)
            return 1
        age = args.age if args.age else 28
        try:
            profile = create_character(name=args.name, description=args.desc, age=age)
            print(json.dumps(profile, indent=2))
            return 0
        except (ValueError, TypeError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    elif args.character_cmd == "list":
        from character_manager import list_characters
        chars = list_characters()
        if chars:
            print("Characters:")
            for name in chars:
                print(f"  {name}")
        else:
            print("No characters found. Create one with: python main.py character create --name ...")
        return 0

    elif args.character_cmd == "show":
        from character_manager import load_character
        try:
            profile = load_character(args.name)
            print(json.dumps(profile, indent=2))
            return 0
        except FileNotFoundError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    elif args.character_cmd == "delete":
        from character_manager import delete_character
        try:
            delete_character(args.name)
            print(f"Character '{args.name}' deleted.")
            return 0
        except FileNotFoundError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    print(f"Unknown character command: {args.character_cmd}", file=sys.stderr)
    return 1


def cmd_shoot(args: argparse.Namespace) -> int:
    from shoot_director import direct_shoot, SHOOT_TYPES

    if not args.character:
        print("ERROR: --character is required", file=sys.stderr)
        return 1

    shoot_type = args.type or "editorial"
    if shoot_type not in SHOOT_TYPES:
        print(f"ERROR: --type must be one of: {SHOOT_TYPES}", file=sys.stderr)
        return 1

    locations = args.locations.split(",") if args.locations else None

    try:
        paths = direct_shoot(
            character_name=args.character,
            shoot_type=shoot_type,
            scene_count=args.count or 10,
            locations=locations,
            explicit=args.explicit,
        )
        print(f"Shoot complete: {len(paths)} scenes")
        for p in paths:
            print(f"  {p}")
        return 0
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_editorial(args: argparse.Namespace) -> int:
    from editorial_writer import write_feature, write_interview

    if not args.character:
        print("ERROR: --character is required", file=sys.stderr)
        return 1

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env", file=sys.stderr)
        return 1

    mode = args.mode or "feature"

    try:
        if mode == "feature":
            theme = args.theme or "lifestyle"
            result = write_feature(
                character_name=args.character,
                theme=theme,
                word_count=args.words or 500,
            )
            print(json.dumps(result, indent=2))

        elif mode == "interview":
            topics = args.topics.split(",") if args.topics else ["career", "lifestyle", "NYC"]
            result = write_interview(character_name=args.character, topics=topics)
            print(result)

        else:
            print(f"ERROR: --mode must be 'feature' or 'interview'", file=sys.stderr)
            return 1

        return 0
    except (ValueError, FileNotFoundError, EnvironmentError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_issue(args: argparse.Namespace) -> int:
    from layout_builder import build_issue
    from character_manager import load_character

    issue_num = args.number
    if not issue_num:
        print("ERROR: --number is required", file=sys.stderr)
        return 1

    character_names = [c.strip() for c in (args.characters or "").split(",") if c.strip()]
    if not character_names:
        print("ERROR: --characters is required (comma-separated names)", file=sys.stderr)
        return 1

    features = []
    for name in character_names:
        try:
            profile = load_character(name)
        except FileNotFoundError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        # Load shoot images if available
        from character_manager import CHARACTERS_DIR
        char_dir = CHARACTERS_DIR / name
        images = []
        if char_dir.exists():
            for shoot_dir in sorted(char_dir.iterdir()):
                if shoot_dir.is_dir():
                    images.extend(
                        str(p) for p in sorted(shoot_dir.glob("scene_*.jpg"))
                    )

        features.append({
            "character": name,
            "images": images[:10],  # max 10 images per feature
            "editorial": {
                "headline": f"{name}: A Portrait",
                "intro": f"{name} is a fictional AI adult character created for NYC Tailblazers.",
                "body": profile.get("description", ""),
                "pull_quote": "",
            },
        })

    cover = args.cover or ""
    try:
        result = build_issue(
            issue_number=issue_num,
            features=features,
            cover_image=cover,
        )
        print("Issue assembled:")
        print(f"  PDF:  {result['pdf_path']}")
        print(f"  HTML: {result['html_path']}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_archive(args: argparse.Namespace) -> int:
    from archive_manager import archive_phase1_5, deadline_status

    # Always show deadline status first
    status = deadline_status()
    print(f"NY AI Act deadline: {status['deadline']}")
    print(f"Status: {status['status']} — {status['message']}")
    print()

    phase = str(args.phase or "1.5")
    source = args.source or str(Path(__file__).parent / "outputs")
    dest = args.dest or str(Path(__file__).parent / "archive")
    dry_run = args.dry_run

    if dry_run:
        print("DRY RUN — no files will be written")

    try:
        result = archive_phase1_5(
            source_dir=source,
            archive_dir=dest,
            dry_run=dry_run,
        )
        print(f"Archive complete:")
        print(f"  Files:    {result['file_count']}")
        print(f"  Size:     {result['total_size_bytes']:,} bytes")
        if result.get("archive_path"):
            print(f"  Archive:  {result['archive_path']}")
        if result.get("manifest_path"):
            print(f"  Manifest: {result['manifest_path']}")
        return 0
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_status(args: argparse.Namespace) -> int:
    from archive_manager import deadline_status
    from character_manager import list_characters

    print("=== porn-magazine-pipeline status ===")
    print()

    # NY AI Act deadline
    dl = deadline_status()
    print(f"NY AI Act deadline: {dl['deadline']}")
    print(f"  {dl['status']}: {dl['message']}")
    print()

    # Characters
    chars = list_characters()
    print(f"Characters: {len(chars)}")
    for c in chars:
        print(f"  {c}")
    print()

    # API keys
    print("API keys:")
    print(f"  ANTHROPIC_API_KEY: {'SET' if os.environ.get('ANTHROPIC_API_KEY') else 'NOT SET'}")
    print(f"  FAL_KEY:           {'SET (images enabled)' if os.environ.get('FAL_KEY') else 'NOT SET (dry-run mode)'}")
    print()

    # Outputs
    output_dir = Path(__file__).parent / "outputs"
    if output_dir.exists():
        issue_dirs = list(output_dir.iterdir())
        print(f"Issues built: {len(issue_dirs)}")
    else:
        print("Issues built: 0")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="porn-magazine-pipeline — AI adult magazine production pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py character create --name "Nova" --desc "adult woman, 28, dark hair" --age 28
  python main.py character list
  python main.py shoot --character Nova --type boudoir --count 10
  python main.py shoot --character Nova --type explicit --count 5 --explicit
  python main.py editorial --character Nova --theme "NYC after dark" --words 500
  python main.py issue --number 1 --characters Nova,Luna --cover outputs/Nova/scene_001.jpg
  python main.py archive --phase 1.5
  python main.py archive --phase 1.5 --dry-run
  python main.py status

COMPLIANCE NOTE:
  All characters must be adults (age 25-45).
  NY AI Transparency Act disclosure required for all synthetic performer content.
  Archive Phase 1.5 content before 2026-06-09.
  18+ only. CCBill/Segpay for payment processing.
""",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    # --- character ---
    char_parser = subparsers.add_parser("character", help="Manage AI characters")
    char_sub = char_parser.add_subparsers(dest="character_cmd", metavar="ACTION")

    create_p = char_sub.add_parser("create", help="Create a new character")
    create_p.add_argument("--name", required=True, help="Character name")
    create_p.add_argument("--desc", required=True, help='Description (must include "adult woman/man", age)')
    create_p.add_argument("--age", type=int, default=28, help="Age 25-45 (default: 28)")

    list_p = char_sub.add_parser("list", help="List all characters")

    show_p = char_sub.add_parser("show", help="Show character profile")
    show_p.add_argument("--name", required=True, help="Character name")

    del_p = char_sub.add_parser("delete", help="Delete a character")
    del_p.add_argument("--name", required=True, help="Character name")

    # --- shoot ---
    shoot_p = subparsers.add_parser("shoot", help="Direct a photo shoot")
    shoot_p.add_argument("--character", required=True, help="Character name")
    shoot_p.add_argument("--type", default="editorial",
                         help="Shoot type: editorial, boudoir, glamour, artistic_nude, explicit")
    shoot_p.add_argument("--count", type=int, default=10, help="Number of scenes (default: 10)")
    shoot_p.add_argument("--locations", help="Comma-separated location list")
    shoot_p.add_argument("--explicit", action="store_true",
                         help="Required flag for explicit shoot type")

    # --- editorial ---
    ed_p = subparsers.add_parser("editorial", help="Write editorial content")
    ed_p.add_argument("--character", required=True, help="Character name")
    ed_p.add_argument("--theme", default="lifestyle", help="Editorial theme")
    ed_p.add_argument("--words", type=int, default=500, help="Word count (default: 500)")
    ed_p.add_argument("--mode", default="feature", choices=["feature", "interview"],
                      help="Content type (default: feature)")
    ed_p.add_argument("--topics", help="Comma-separated interview topics (for --mode interview)")

    # --- issue ---
    issue_p = subparsers.add_parser("issue", help="Assemble a magazine issue")
    issue_p.add_argument("--number", type=int, required=True, help="Issue number")
    issue_p.add_argument("--characters", required=True, help="Comma-separated character names")
    issue_p.add_argument("--cover", default="", help="Path to cover image")
    issue_p.add_argument("--output-dir", help="Override output directory")

    # --- archive ---
    archive_p = subparsers.add_parser("archive", help="Archive Phase 1.5 content")
    archive_p.add_argument("--phase", default="1.5", help="Phase to archive (default: 1.5)")
    archive_p.add_argument("--source", help="Source directory (default: outputs/)")
    archive_p.add_argument("--dest", help="Archive destination (default: archive/)")
    archive_p.add_argument("--dry-run", action="store_true", help="Scan without writing archive")

    # --- status ---
    status_p = subparsers.add_parser("status", help="Show pipeline status and deadline info")

    return parser


def main() -> int:
    _setup_logging()
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    dispatch = {
        "character": cmd_character,
        "shoot": cmd_shoot,
        "editorial": cmd_editorial,
        "issue": cmd_issue,
        "archive": cmd_archive,
        "status": cmd_status,
    }

    handler = dispatch.get(args.command)
    if not handler:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        parser.print_help()
        return 1

    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
