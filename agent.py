#!/usr/bin/env python3
"""
porn-magazine-pipeline — Background Agent Daemon

Runs on a schedule, processes a job queue, auto-generates content.
Job queue lives in queue.json. Logs to agent.log.

Usage:
  python agent.py              # process one queue pass then exit
  python agent.py --loop       # run forever (60-min interval)
  python agent.py --status     # show queue + deadline status
  python agent.py --add-job    # add a job to the queue (interactive)
  python agent.py --enqueue '{"type":"shoot","character":"Nova","shoot_type":"editorial"}'
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PIPELINE_DIR = Path(__file__).parent
QUEUE_FILE = PIPELINE_DIR / "queue.json"
LOG_FILE = PIPELINE_DIR / "agent.log"
STATE_FILE = PIPELINE_DIR / "agent_state.json"

NY_AI_ACT_DEADLINE = datetime(2026, 6, 9, tzinfo=timezone.utc)
LOOP_INTERVAL_SECONDS = 3600  # 1 hour default

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("pm-agent")


# ── Queue management ──────────────────────────────────────────────────────────

def load_queue() -> list:
    if QUEUE_FILE.exists():
        return json.loads(QUEUE_FILE.read_text())
    return []


def save_queue(queue: list):
    QUEUE_FILE.write_text(json.dumps(queue, indent=2))


def enqueue(job: dict):
    queue = load_queue()
    job["queued_at"] = datetime.now(timezone.utc).isoformat()
    job["status"] = "pending"
    queue.append(job)
    save_queue(queue)
    log.info(f"Enqueued job: {job['type']} — {job}")


def dequeue_next() -> dict | None:
    queue = load_queue()
    for i, job in enumerate(queue):
        if job.get("status") == "pending":
            queue[i]["status"] = "running"
            queue[i]["started_at"] = datetime.now(timezone.utc).isoformat()
            save_queue(queue)
            return (i, job)
    return None


def mark_done(idx: int, result: dict, success: bool):
    queue = load_queue()
    queue[idx]["status"] = "done" if success else "failed"
    queue[idx]["finished_at"] = datetime.now(timezone.utc).isoformat()
    queue[idx]["result"] = result
    save_queue(queue)


# ── Job handlers ──────────────────────────────────────────────────────────────

def handle_shoot(job: dict) -> dict:
    from shoot_director import direct_shoot
    character = job.get("character")
    shoot_type = job.get("shoot_type", "editorial")
    count = job.get("count", 5)
    explicit = job.get("explicit", False)

    if not os.environ.get("FAL_KEY"):
        log.warning("FAL_KEY not set — shoot will be dry-run (no images generated)")

    paths = direct_shoot(
        character_name=character,
        shoot_type=shoot_type,
        scene_count=count,
        explicit=explicit,
    )
    log.info(f"Shoot complete: {len(paths)} scenes for {character}")
    return {"scenes": len(paths), "paths": [str(p) for p in paths]}


def handle_editorial(job: dict) -> dict:
    from editorial_writer import write_feature, write_interview
    character = job.get("character")
    mode = job.get("mode", "feature")
    theme = job.get("theme", "lifestyle")
    words = job.get("words", 500)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.warning("ANTHROPIC_API_KEY not set — editorial skipped")
        return {"error": "ANTHROPIC_API_KEY not set"}

    if mode == "interview":
        topics = job.get("topics", ["career", "lifestyle", "NYC"])
        result = write_interview(character_name=character, topics=topics)
    else:
        result = write_feature(character_name=character, theme=theme, word_count=words)

    log.info(f"Editorial written for {character} ({mode})")
    return result if isinstance(result, dict) else {"content": str(result)}


def handle_issue(job: dict) -> dict:
    from layout_builder import build_issue
    from character_manager import load_character, CHARACTERS_DIR

    issue_num = job.get("issue_number", 1)
    character_names = job.get("characters", [])

    features = []
    for name in character_names:
        try:
            profile = load_character(name)
        except FileNotFoundError:
            log.warning(f"Character not found: {name}")
            continue
        char_dir = CHARACTERS_DIR / name
        images = []
        if char_dir.exists():
            for shoot_dir in sorted(char_dir.iterdir()):
                if shoot_dir.is_dir():
                    images.extend(str(p) for p in sorted(shoot_dir.glob("scene_*.jpg")))
        features.append({
            "character": name,
            "images": images[:10],
            "editorial": {
                "headline": f"{name}: A Portrait",
                "intro": f"{name} is a fictional AI adult character.",
                "body": profile.get("description", ""),
                "pull_quote": "",
            },
        })

    result = build_issue(issue_number=issue_num, features=features, cover_image="")
    log.info(f"Issue {issue_num} assembled")
    return result


def handle_archive(job: dict) -> dict:
    from archive_manager import archive_phase1_5
    source = job.get("source", str(PIPELINE_DIR / "outputs"))
    dest = job.get("dest", str(PIPELINE_DIR / "archive"))
    dry_run = job.get("dry_run", False)
    result = archive_phase1_5(source_dir=source, archive_dir=dest, dry_run=dry_run)
    log.info(f"Archive complete: {result.get('file_count', 0)} files")
    return result


def handle_character_create(job: dict) -> dict:
    from character_manager import create_character
    profile = create_character(
        name=job["name"],
        description=job["description"],
        age=job.get("age", 28),
    )
    log.info(f"Character created: {job['name']}")
    return profile


JOB_HANDLERS = {
    "shoot": handle_shoot,
    "editorial": handle_editorial,
    "issue": handle_issue,
    "archive": handle_archive,
    "character_create": handle_character_create,
}


# ── Compliance check ──────────────────────────────────────────────────────────

def check_deadline():
    now = datetime.now(timezone.utc)
    days_left = (NY_AI_ACT_DEADLINE - now).days
    if days_left <= 0:
        log.error("NY AI Transparency Act deadline PASSED — all Phase 1.5 content must already be archived!")
    elif days_left <= 7:
        log.warning(f"URGENT: NY AI Act deadline in {days_left} days — run archive immediately")
    elif days_left <= 30:
        log.warning(f"NY AI Act deadline in {days_left} days — schedule archive soon")
    else:
        log.info(f"NY AI Act deadline: {days_left} days remaining (June 9, 2026)")


# ── Main loop ─────────────────────────────────────────────────────────────────

def process_queue():
    check_deadline()
    processed = 0
    while True:
        item = dequeue_next()
        if item is None:
            break
        idx, job = item
        job_type = job.get("type", "unknown")
        log.info(f"Processing job [{idx}]: {job_type}")
        handler = JOB_HANDLERS.get(job_type)
        if not handler:
            log.error(f"Unknown job type: {job_type}")
            mark_done(idx, {"error": f"unknown type: {job_type}"}, success=False)
            continue
        try:
            result = handler(job)
            mark_done(idx, result, success=True)
            log.info(f"Job [{idx}] done: {job_type}")
        except Exception as exc:
            log.error(f"Job [{idx}] failed: {exc}", exc_info=True)
            mark_done(idx, {"error": str(exc)}, success=False)
        processed += 1
    if processed == 0:
        log.info("Queue empty — nothing to process")
    return processed


def show_status():
    from archive_manager import deadline_status
    from character_manager import list_characters

    print("\n=== porn-magazine-pipeline agent status ===\n")
    dl = deadline_status()
    print(f"NY AI Act deadline: {dl['deadline']}")
    print(f"  {dl['status']}: {dl['message']}\n")

    chars = list_characters()
    print(f"Characters: {len(chars)}")
    for c in chars:
        print(f"  {c}")

    queue = load_queue()
    pending = [j for j in queue if j.get("status") == "pending"]
    running = [j for j in queue if j.get("status") == "running"]
    done = [j for j in queue if j.get("status") == "done"]
    failed = [j for j in queue if j.get("status") == "failed"]

    print(f"\nQueue: {len(queue)} total")
    print(f"  pending: {len(pending)}")
    print(f"  running: {len(running)}")
    print(f"  done:    {len(done)}")
    print(f"  failed:  {len(failed)}")

    if pending:
        print("\nPending jobs:")
        for j in pending:
            print(f"  [{j['type']}] {j}")

    print(f"\nLog: {LOG_FILE}")
    print(f"Queue: {QUEUE_FILE}")

    print(f"\nAPI keys:")
    print(f"  ANTHROPIC_API_KEY: {'SET' if os.environ.get('ANTHROPIC_API_KEY') else 'NOT SET'}")
    print(f"  FAL_KEY:           {'SET' if os.environ.get('FAL_KEY') else 'NOT SET (dry-run mode)'}")


def main():
    parser = argparse.ArgumentParser(description="porn-magazine-pipeline background agent")
    parser.add_argument("--loop", action="store_true", help="Run forever with 1-hour interval")
    parser.add_argument("--interval", type=int, default=LOOP_INTERVAL_SECONDS,
                        help="Loop interval in seconds (default: 3600)")
    parser.add_argument("--status", action="store_true", help="Show queue + deadline status")
    parser.add_argument("--enqueue", metavar="JSON", help="Add a job JSON string to the queue")
    args = parser.parse_args()

    if args.status:
        show_status()
        return

    if args.enqueue:
        job = json.loads(args.enqueue)
        enqueue(job)
        print(f"Job enqueued: {job}")
        return

    if args.loop:
        log.info(f"Agent loop started (interval: {args.interval}s)")
        while True:
            log.info("--- Queue pass start ---")
            process_queue()
            log.info(f"--- Queue pass done. Sleeping {args.interval}s ---")
            time.sleep(args.interval)
    else:
        log.info("Single queue pass")
        process_queue()


if __name__ == "__main__":
    main()
