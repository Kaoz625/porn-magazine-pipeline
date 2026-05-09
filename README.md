# porn-magazine-pipeline

AI content generation pipeline for Blazing Tails magazine (Phase 1.5).  
All characters are fictional adults created by AI. Not based on any real person.

**URGENT:** NY AI Transparency Act takes effect June 9, 2026. Archive Phase 1.5 content before that date.

---

## Quick Start

```bash
cd pipeline/
pip install -r requirements.txt
cp .env.example .env   # add FAL_KEY and ANTHROPIC_API_KEY

# Check status + days remaining until NY AI Act deadline
python main.py status

# Resume batch generation (picks up where it left off)
python batch_generate.py --resume

# Generate a specific edition
python batch_generate.py --edition alexandrite-vol1

# Dry-run (print prompts, no API calls)
python batch_generate.py --dry-run --edition ruby-vol1

# Archive Phase 1.5 content (run before June 9, 2026)
python main.py archive --phase 1.5
```

---

## Pipeline Architecture

```
pipeline/
├── main.py               # CLI entry point
├── agent.py              # Background daemon (queue-based)
├── batch_generate.py     # Bulk 2,520-image generator with --resume
├── character_manager.py  # Character profiles + NY AI disclosure
├── shoot_director.py     # Scene prompts + fal.ai image generation
├── archive_manager.py    # Phase 1.5 archival + SHA-256 manifests
├── editorial_writer.py   # Claude-written magazine editorial
├── layout_builder.py     # PDF + HTML issue assembly
├── safety_check.py       # Zero-tolerance content safety gate
├── watermark.py          # EXIF synthetic metadata embedding
├── requirements.txt      # Python dependencies
├── COMPLIANCE.md         # Full compliance documentation
├── FREE_PROVIDERS.md     # Image generation provider guide
├── queue.json            # Job queue (agent.py)
└── outputs/              # Generated images by edition
    ├── pearls-vol1/
    ├── onyx-vol1/
    └── ...
```

---

## Characters

84 total AI characters across 7 categories × 2 editions each.  
Full roster: `characters/INDEX.md`

Categories:
- **Pearls** — White / Caucasian (vol1: Southern Girls in the City, vol2: All-American Originals)
- **Onyx** — Black / African American (vol1: Queens of Brooklyn, vol2: Harlem Renaissance)
- **Jade** — East Asian (vol1: Tokyo Meets NYC, vol2: Silk Road Stories)
- **Amber** — Latina / Hispanic (vol1: Caliente, vol2: Mami NYC)
- **Sapphire** — Lesbian / Same-Sex (vol1: Girls Who Know, vol2: Brooklyn Soft Launch)
- **Alexandrite** — Mixed / Multiracial (vol1: New York Melting Pot, vol2: Every Shade of NYC)
- **Ruby** — Hentai / Anime (vol1: Tokyo Dreams, vol2: Anime NYC)

Each character has a 4-file persona system: `persona.md`, `flux.md`, `voice.md`, `brain.md`

Generate all character files:
```bash
python characters/generate_all.py
```

---

## Image Generation

Uses `fal.ai` (FLUX models) via `FAL_KEY`. Falls back to NVIDIA NIM if rate-limited.  
See `FREE_PROVIDERS.md` for full provider chain (9 providers documented).

Every generated image:
- Gets EXIF `UserComment` with `synthetic_performer: true` metadata
- Is logged to `outputs/batch_progress.json`
- Passes `safety_check()` before generation (raises `ValueError` on any blocked content)

---

## NY AI Transparency Act Compliance

**Deadline: June 9, 2026**

All content includes "synthetic performer" disclosure:
- EXIF metadata on every image
- `ny_ai_disclosure` field in every character JSON
- Footer on every PDF page and HTML issue
- Age gate on HTML issues (18+ confirmation required)

Archive command creates a timestamped ZIP + SHA-256 manifest:
```bash
python main.py archive --phase 1.5
```

See `COMPLIANCE.md` for full compliance documentation.

---

## Safety

`safety_check.py` is called before every generation. It:
- Blocks all minor-related terms (raises `ValueError` immediately)
- Requires explicit adult descriptors in every prompt
- Has no bypass mechanism — no flag, env var, or override exists

All characters are fictional adults (age 25–45). Character creation API rejects ages below 25.

---

## API Keys Required

```env
FAL_KEY=your_fal_key          # Image generation (fal.ai)
ANTHROPIC_API_KEY=your_key    # Editorial writing (Claude)
NVIDIA_API_KEY=your_key       # Optional fallback (NVIDIA NIM)
```

---

## Current Generation Status

See `STATUS.md` in the repo root for current progress (1,731/2,520 images done).
