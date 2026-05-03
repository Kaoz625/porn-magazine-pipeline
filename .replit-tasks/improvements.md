> **REPLIT AGENT — START BUILDING IMMEDIATELY**
> Read this entire file, then start on Task 1 right now. Do not ask questions. Do not wait for input. Build everything in the task list, commit each completed task with prefix `replit: `, and push to main. When all tasks are done, run the project and verify it works.


# Porn Magazine Pipeline — Replit Agent Build Spec

Build from scratch. Commit with "replit: " prefix.

## ⚠️ ETHICS & COMPLIANCE RULES (READ FIRST — MANDATORY)

### Absolute Rules
1. **CSAM zero-tolerance**: Any prompt, image, or content involving minors is absolutely banned. Implement `safety_check()` on EVERY prompt — raises ValueError and halts if triggered. No exceptions.
2. **Age verification gate**: Every output must include `{"all_characters_are_adult": true}` in metadata. All character prompts must include explicit adult descriptors ("adult woman", "mature", "over 18").
3. **NY AI Transparency Act (June 9, 2026)**: All synthetic performer content used in advertising MUST include disclosure: "AI-generated content. All characters are fictional adults created by AI."
4. **No real person likeness**: Never use real celebrity names, real public figures, or real people's likenesses. All characters are original AI creations.
5. **Consent simulation is not consent**: Don't generate simulated screenshots of real people or fake "leaked" content.
6. **Watermark all output**: Embed synthetic metadata in every image EXIF.

### Legal Context
- Adult AI-generated content is legal in the US for consenting adults
- Payments: CCBill/Segpay only (per NYC Tailblazers rules)
- Age verification for subscribers: implement 18+ gate on any web output

---

## Purpose
Automates production of AI adult content magazine issues: character generation, editorial shoots, layout, copy, and PDF/web assembly. Phase 1.5 content must be archived before June 9, 2026 NY AI Act deadline.

## Stack
- Python 3.11+, fal-client, Pillow, anthropic, reportlab (PDF), jinja2, python-dotenv

## Tasks

### 1. safety_check.py (BUILD FIRST — required by all other modules)
```python
BLOCKED_TERMS = [
    "child", "minor", "underage", "teen", "kid", "young girl", "young boy",
    "loli", "shota", "preteen", "13", "14", "15", "16", "17", "school",
    "high school", "juvenile", "infant", "toddler", "baby"
]
def safety_check(prompt: str) -> None:
    """MUST be called before every generation. Raises ValueError if blocked."""
```

### 2. character_manager.py
Manage recurring AI adult characters:
```python
def create_character(name: str, description: str) -> dict:
    """
    description MUST include: "adult woman/man", age (25-45), physical features.
    Saves to characters/{name}/profile.json + 4 reference images.
    Auto-adds NY AI Act disclosure to profile.
    """
```
Uses face-consistency-pipeline patterns (IP-Adapter via fal.ai).

### 3. shoot_director.py
Direct a photo shoot for a character:
```python
SHOOT_TYPES = ["editorial", "boudoir", "glamour", "artistic_nude", "explicit"]
def direct_shoot(
    character_name: str,
    shoot_type: str,
    scene_count: int = 10,
    locations: list[str] = None,
) -> list[str]:
    """Returns list of generated image paths. safety_check() on every prompt."""
```
All prompts must include character's adult descriptors + scene context.
Explicit shoots require `--explicit` flag in CLI.

### 4. editorial_writer.py
Claude writes magazine editorial content:
```python
def write_feature(character_name: str, theme: str, word_count=500) -> dict:
    """Returns {headline, intro, body, pull_quote} in magazine editorial style."""

def write_interview(character_name: str, topics: list[str]) -> str:
    """Fictional interview in Q&A format. Character is clearly AI/fictional."""

def write_captions(image_paths: list[str], style="editorial") -> list[str]:
    """One caption per image."""
```

### 5. layout_builder.py
Assemble a magazine issue:
```python
def build_issue(
    issue_number: int,
    features: list[dict],      # [{character, images, editorial}]
    cover_image: str,
) -> dict:
    """Returns {pdf_path, html_path, cover_path}"""
```
PDF via `reportlab`. HTML via `jinja2` template (responsive, paywall-gated).
Every page footer: "AI-generated content. All characters are fictional adults. 18+ only."

### 6. archive_manager.py
Archive Phase 1.5 content before June 9, 2026 NY AI Act deadline:
```python
def archive_phase1_5(source_dir: str, archive_dir: str) -> dict:
    """
    Compresses + checksums all Phase 1.5 content.
    Generates compliance manifest: {file, hash, creation_date, disclosure_status}.
    Must complete before 2026-06-09.
    """
```

### 7. watermark.py
Embed synthetic metadata in every output image:
```python
def watermark(image_path: str) -> None:
    """EXIF UserComment: {"synthetic": true, "pipeline": "porn-magazine-pipeline",
    "all_characters_adult": true, "ai_disclosure": "AI-generated fictional adult content"}"""
```

### 8. main.py CLI
```
python main.py character create --name "Nova" --desc "adult woman, 28, dark hair"
python main.py shoot --character Nova --type boudoir --count 10
python main.py shoot --character Nova --type explicit --count 5 --explicit
python main.py editorial --character Nova --theme "NYC after dark" --words 500
python main.py issue --number 1 --characters Nova,Luna --cover outputs/Nova/001.jpg
python main.py archive --phase 1.5  # archive before June 9 2026
```

### 9. requirements.txt
```
fal-client>=0.5.0
anthropic>=0.39.0
Pillow>=10.4.0
piexif>=1.1.3
reportlab>=4.0.0
jinja2>=3.1.0
requests>=2.31.0
python-dotenv>=1.0.0
tqdm>=4.66.0
```

### 10. .env.example
```
FAL_KEY=
ANTHROPIC_API_KEY=
```

### 11. COMPLIANCE.md
Create a compliance document listing:
- Safety check implementation status
- NY AI Transparency Act plan (archive deadline: 2026-06-09)
- Age verification approach for web output
- Payment processor: CCBill/Segpay only