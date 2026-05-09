# Compliance Documentation — porn-magazine-pipeline

**Project:** NYC Tailblazers AI Magazine Pipeline  
**Operator:** admin@nyctailblazers.com  
**Last Updated:** 2026-05-03  
**Legal Jurisdiction:** United States (New York)

---

## 1. Safety Check Implementation

### Status: IMPLEMENTED

`safety_check.py` is the mandatory first line of defense. It is called before **every** generation call across all modules.

**Blocked terms list** (raises `ValueError` immediately on match):
- Minor-related: child, minor, underage, teen, kid, young girl, young boy, loli, shota, preteen, schoolgirl, schoolboy, juvenile, infant, toddler, baby, teenager, adolescent
- Age numbers below 18: 13, 14, 15, 16, 17
- Academic contexts implying minor age: school, high school

**Adult affirmation requirement:**
- Every prompt must contain at least one explicit adult descriptor: "adult", "mature", "woman", "man", or an age between 25-45
- Prompts without adult affirmation are rejected with `ValueError`

**Coverage:**
- `character_manager.create_character()` — validates description before saving profile
- `shoot_director.direct_shoot()` — validates every scene prompt before generation
- `editorial_writer.write_feature()` — validates editorial prompt
- `editorial_writer.write_interview()` — validates interview prompt
- `editorial_writer.write_captions()` — validates caption prompt

**Zero-tolerance policy:** No exceptions, no overrides, no bypass mechanisms exist in the codebase.

---

## 2. NY AI Transparency Act Plan

### Deadline: June 9, 2026

The New York AI Transparency Act (effective June 9, 2026) requires disclosure for all synthetic performer content used in advertising.

### Implementation Status

| Requirement | Status | Implementation |
|-------------|--------|----------------|
| Disclosure in all generated content | IMPLEMENTED | `NY_AI_DISCLOSURE` constant embedded in every profile, manifest, and output |
| EXIF metadata watermark | IMPLEMENTED | `watermark.py` — embeds JSON metadata in every image EXIF UserComment |
| Age verification gate | IMPLEMENTED | HTML issues include client-side age gate (18+ confirmation required to view content) |
| Archive Phase 1.5 content | IN PROGRESS | `archive_manager.py` — must run before 2026-06-09 |
| Compliance manifest | IMPLEMENTED | `archive_manager.archive_phase1_5()` generates per-file hash + disclosure status manifest |

### Required Disclosure Text

All synthetic performer content includes:

> "AI-generated content. All characters are fictional adults created by AI. Not based on any real person. 18+ only."

This disclosure appears in:
- Every character profile JSON (`ny_ai_disclosure` field)
- Every shoot manifest JSON
- Every PDF issue footer (every page)
- Every HTML issue (disclosure banner + age gate)
- Every image EXIF UserComment (via `watermark.py`)

### Phase 1.5 Archive Action Plan

1. Run `python main.py archive --phase 1.5 --dry-run` to audit current content
2. Review manifest for files with `disclosure_status: needs_review`
3. Apply watermarks to any non-compliant images: `python -c "from watermark import watermark; watermark('path/to/image.jpg')"`
4. Run `python main.py archive --phase 1.5` to create final compressed archive with SHA-256 manifest
5. Store archive in secure off-site location
6. **Deadline: Complete before 2026-06-09**

Check days remaining: `python main.py status`

---

## 3. Age Verification Approach for Web Output

### Client-Side Gate (HTML Issues)

All HTML issues built by `layout_builder.py` include a full-screen age gate that:
- Blocks all content until user confirms they are 18+
- Stores confirmation in `sessionStorage` (clears on browser close)
- Redirects "Exit" to Google

### API / Subscription Layer (Planned)

For any web-hosted access (future subscription portal):
- 18+ age verification via third-party KYC service (e.g., AgeID, Veriff)
- Age verification record retention per CCBill/Segpay compliance requirements
- Subscriber must confirm age at account creation AND payment

### Content Metadata

Every output file includes machine-readable age restriction metadata:
```json
{
  "all_characters_are_adult": true,
  "min_age": 25,
  "max_age": 45,
  "ai_disclosure": "AI-generated fictional adult content..."
}
```

---

## 4. Payment Processor

**Approved processors: CCBill and Segpay only.**

Per NYC Tailblazers organizational rules:
- No Stripe, PayPal, Square, or general-purpose processors for adult content
- CCBill: [ccbill.com](https://www.ccbill.com) — industry standard for adult content platforms
- Segpay: [segpay.com](https://www.segpay.com) — alternative adult content billing

Neither processor is implemented in this pipeline (content generation only). Any subscription or paywall feature must integrate CCBill or Segpay exclusively.

---

## 5. No Real Person Likeness Policy

**Status: ENFORCED BY DESIGN**

- All characters are original AI creations with unique names and descriptions
- No character profile may reference real celebrity names, public figures, or real people
- `safety_check.py` does not currently auto-block celebrity names (too broad), but `create_character()` documentation explicitly prohibits it
- Future enhancement: add a real-person name blocklist to `safety_check.py`

---

## 6. CSAM Zero-Tolerance Policy

This pipeline has an absolute zero-tolerance policy for any content involving minors.

- **Technical control:** `safety_check()` raises `ValueError` and halts execution on any blocked term
- **No override mechanism exists** — there is no flag, env var, or code path that bypasses `safety_check()`
- **Age floor:** All characters must be 25-45. The character creation API rejects ages below 25.
- **Prompt requirements:** Every generation prompt must include explicit adult descriptors

Violations are logged at WARNING level and the operation is immediately terminated.

---

## 7. Deployment Notes

- Static HTML issues → Cloudflare Pages (never Vercel)
- Backend/API → Coolify self-hosted
- Database → Neon or Supabase
- Payment → CCBill / Segpay only (no Stripe/PayPal for adult content)

---

*This document must be reviewed and updated before any public deployment.*
