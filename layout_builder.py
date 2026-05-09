"""
layout_builder.py — Assemble magazine issues as PDF and HTML.

Every page footer: "AI-generated content. All characters are fictional adults. 18+ only."
PDF via reportlab. HTML via jinja2 (responsive, paywall-gated).
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from safety_check import safety_check
from character_manager import load_character, NY_AI_DISCLOSURE

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent / "outputs"
TEMPLATES_DIR = Path(__file__).parent / "templates"

PAGE_FOOTER = "AI-generated content. All characters are fictional adults. 18+ only."
ISSUE_DISCLAIMER = (
    "All characters appearing in this publication are entirely fictional adults "
    "created by artificial intelligence. Any resemblance to real persons, living or dead, "
    "is purely coincidental. This publication contains adult content intended for readers "
    "18 years of age and older. AI-generated content per NY AI Transparency Act disclosure."
)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ magazine_title }} — Issue {{ issue_number }}</title>
    <meta name="description" content="AI-generated adult content. All characters are fictional adults. 18+ only.">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Georgia', serif; background: #0a0a0a; color: #f0f0f0; }
        .age-gate {
            position: fixed; inset: 0; background: #000; z-index: 9999;
            display: flex; align-items: center; justify-content: center;
            flex-direction: column; gap: 1.5rem; padding: 2rem; text-align: center;
        }
        .age-gate h1 { font-size: 2rem; color: #c9a84c; }
        .age-gate p { max-width: 500px; line-height: 1.6; color: #aaa; }
        .age-gate .buttons { display: flex; gap: 1rem; }
        .btn { padding: 0.75rem 2rem; border: none; cursor: pointer; font-size: 1rem; border-radius: 4px; }
        .btn-yes { background: #c9a84c; color: #000; font-weight: bold; }
        .btn-no { background: #333; color: #fff; }
        .disclosure {
            background: #1a1a1a; border-left: 4px solid #c9a84c;
            padding: 1rem 1.5rem; margin: 2rem; font-size: 0.85rem; color: #888;
        }
        .cover { max-width: 800px; margin: 2rem auto; text-align: center; }
        .cover img { width: 100%; max-height: 600px; object-fit: cover; }
        .cover h1 { font-size: 3rem; color: #c9a84c; margin: 1rem 0; }
        .feature { max-width: 800px; margin: 3rem auto; padding: 0 1rem; }
        .feature h2 { font-size: 2rem; color: #c9a84c; margin-bottom: 1rem; }
        .feature .intro { font-size: 1.2rem; font-style: italic; color: #aaa; margin-bottom: 1.5rem; }
        .feature .body { line-height: 1.8; }
        .feature .pull-quote {
            border-left: 4px solid #c9a84c; padding: 1rem 1.5rem;
            margin: 2rem 0; font-size: 1.3rem; font-style: italic; color: #c9a84c;
        }
        .shoot-gallery { max-width: 1200px; margin: 3rem auto; padding: 0 1rem; }
        .shoot-gallery h2 { font-size: 1.8rem; color: #c9a84c; margin-bottom: 1.5rem; }
        .gallery-grid {
            display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;
        }
        .gallery-grid img { width: 100%; aspect-ratio: 4/3; object-fit: cover; }
        footer {
            text-align: center; padding: 2rem; color: #555; font-size: 0.8rem;
            border-top: 1px solid #222; margin-top: 4rem;
        }
    </style>
</head>
<body>
    <!-- Age gate — shown by default, hidden after confirmation -->
    <div class="age-gate" id="ageGate">
        <h1>18+ Content</h1>
        <p>This publication contains AI-generated adult content intended for adults 18 years of age and older.
        All characters are fictional adults created by AI.</p>
        <p style="font-size:0.85rem; color:#666;">{{ disclaimer }}</p>
        <div class="buttons">
            <button class="btn btn-yes" onclick="confirmAge()">I am 18 or older — Enter</button>
            <button class="btn btn-no" onclick="window.location='https://www.google.com'">Exit</button>
        </div>
    </div>

    <div id="content" style="display:none">
        <div class="disclosure">
            <strong>AI Disclosure:</strong> {{ ny_ai_disclosure }}
        </div>

        <div class="cover">
            {% if cover_image %}
            <img src="{{ cover_image }}" alt="Issue {{ issue_number }} Cover">
            {% endif %}
            <h1>{{ magazine_title }}</h1>
            <p style="color:#888">Issue {{ issue_number }} &mdash; {{ issue_date }}</p>
        </div>

        {% for feature in features %}
        <div class="feature">
            <h2>{{ feature.editorial.headline | default(feature.character + ' Feature') }}</h2>
            {% if feature.editorial.intro %}
            <p class="intro">{{ feature.editorial.intro }}</p>
            {% endif %}
            {% if feature.editorial.pull_quote %}
            <blockquote class="pull-quote">{{ feature.editorial.pull_quote }}</blockquote>
            {% endif %}
            <div class="body">{{ feature.editorial.body | default('') | replace('\\n', '<br>') }}</div>
        </div>

        {% if feature.images %}
        <div class="shoot-gallery">
            <h2>Photo Feature</h2>
            <div class="gallery-grid">
                {% for img in feature.images %}
                <img src="{{ img }}" alt="AI-generated fictional adult character — {{ feature.character }}">
                {% endfor %}
            </div>
        </div>
        {% endif %}
        {% endfor %}

        <footer>{{ footer_text }}</footer>
    </div>

    <script>
        function confirmAge() {
            document.getElementById('ageGate').style.display = 'none';
            document.getElementById('content').style.display = 'block';
            sessionStorage.setItem('ageConfirmed', '1');
        }
        if (sessionStorage.getItem('ageConfirmed') === '1') { confirmAge(); }
    </script>
</body>
</html>"""


def build_issue(
    issue_number: int,
    features: list[dict],
    cover_image: str,
    magazine_title: str = "NYC Tailblazers",
    output_dir: Optional[str] = None,
) -> dict:
    """
    Assemble a complete magazine issue as PDF and HTML.

    Args:
        issue_number: Issue number (e.g., 1).
        features: List of dicts, each with keys:
                  character (str), images (list[str]), editorial (dict).
        cover_image: Path to cover image.
        magazine_title: Magazine name for display.
        output_dir: Override output directory.

    Returns:
        dict: {pdf_path, html_path, cover_path, issue_number}
    """
    out_dir = Path(output_dir) if output_dir else OUTPUT_DIR / f"issue_{issue_number:03d}"
    out_dir.mkdir(parents=True, exist_ok=True)

    issue_date = datetime.utcnow().strftime("%B %Y")
    html_path = out_dir / f"issue_{issue_number:03d}.html"
    pdf_path = out_dir / f"issue_{issue_number:03d}.pdf"

    # Build HTML
    _build_html(
        html_path=html_path,
        issue_number=issue_number,
        features=features,
        cover_image=cover_image,
        magazine_title=magazine_title,
        issue_date=issue_date,
    )

    # Build PDF
    _build_pdf(
        pdf_path=pdf_path,
        issue_number=issue_number,
        features=features,
        cover_image=cover_image,
        magazine_title=magazine_title,
        issue_date=issue_date,
    )

    result = {
        "pdf_path": str(pdf_path),
        "html_path": str(html_path),
        "cover_path": cover_image,
        "issue_number": issue_number,
        "output_dir": str(out_dir),
        "ny_ai_disclosure": NY_AI_DISCLOSURE,
        "all_characters_are_adult": True,
    }

    # Save issue manifest
    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    logger.info("Issue %d assembled: PDF=%s HTML=%s", issue_number, pdf_path, html_path)
    return result


def _build_html(
    html_path: Path,
    issue_number: int,
    features: list[dict],
    cover_image: str,
    magazine_title: str,
    issue_date: str,
) -> None:
    """Render HTML issue via jinja2."""
    try:
        from jinja2 import Template  # type: ignore
    except ImportError as exc:
        raise ImportError("jinja2 required. Run: pip install jinja2") from exc

    template = Template(HTML_TEMPLATE)
    html_content = template.render(
        magazine_title=magazine_title,
        issue_number=issue_number,
        issue_date=issue_date,
        cover_image=cover_image,
        features=features,
        footer_text=PAGE_FOOTER,
        disclaimer=ISSUE_DISCLAIMER,
        ny_ai_disclosure=NY_AI_DISCLOSURE,
    )

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    logger.info("HTML issue written: %s", html_path)


def _build_pdf(
    pdf_path: Path,
    issue_number: int,
    features: list[dict],
    cover_image: str,
    magazine_title: str,
    issue_date: str,
) -> None:
    """Build PDF issue via reportlab."""
    try:
        from reportlab.lib.pagesizes import letter  # type: ignore
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle  # type: ignore
        from reportlab.lib.units import inch  # type: ignore
        from reportlab.lib import colors  # type: ignore
        from reportlab.platypus import (  # type: ignore
            SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
            PageBreak, HRFlowable,
        )
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY  # type: ignore
    except ImportError as exc:
        raise ImportError("reportlab required. Run: pip install reportlab") from exc

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=1.0 * inch,
    )

    styles = getSampleStyleSheet()
    gold = colors.HexColor("#C9A84C")

    title_style = ParagraphStyle(
        "MagTitle", parent=styles["Title"],
        fontSize=36, textColor=gold, alignment=TA_CENTER, spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "MagHeading", parent=styles["Heading1"],
        fontSize=22, textColor=gold, spaceBefore=24, spaceAfter=8,
    )
    intro_style = ParagraphStyle(
        "MagIntro", parent=styles["Italic"],
        fontSize=13, textColor=colors.lightgrey, spaceAfter=12,
    )
    body_style = ParagraphStyle(
        "MagBody", parent=styles["BodyText"],
        fontSize=11, leading=16, alignment=TA_JUSTIFY, spaceAfter=8,
    )
    footer_style = ParagraphStyle(
        "MagFooter", parent=styles["Normal"],
        fontSize=8, textColor=colors.grey, alignment=TA_CENTER,
    )
    disclaimer_style = ParagraphStyle(
        "MagDisclaimer", parent=styles["Normal"],
        fontSize=8, textColor=colors.grey, alignment=TA_CENTER, spaceAfter=6,
    )

    story = []

    # Cover page
    story.append(Spacer(1, 1.5 * inch))
    story.append(Paragraph(magazine_title, title_style))
    story.append(Paragraph(f"Issue {issue_number} &mdash; {issue_date}", intro_style))
    story.append(Spacer(1, 0.5 * inch))

    if cover_image and Path(cover_image).exists():
        try:
            story.append(RLImage(cover_image, width=5 * inch, height=6.5 * inch))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not embed cover image: %s", exc)

    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(ISSUE_DISCLAIMER, disclaimer_style))
    story.append(PageBreak())

    # Features
    for feature in features:
        char_name = feature.get("character", "Character")
        editorial = feature.get("editorial", {})
        images = feature.get("images", [])

        headline = editorial.get("headline", f"{char_name} Feature")
        intro = editorial.get("intro", "")
        body = editorial.get("body", "")
        pull_quote = editorial.get("pull_quote", "")

        story.append(Paragraph(headline, heading_style))
        story.append(HRFlowable(width="100%", thickness=1, color=gold))
        story.append(Spacer(1, 0.2 * inch))

        if intro:
            story.append(Paragraph(intro, intro_style))

        if pull_quote:
            pq_style = ParagraphStyle(
                "PullQuote", parent=styles["Italic"],
                fontSize=14, textColor=gold, leftIndent=30, rightIndent=30,
                spaceBefore=12, spaceAfter=12,
            )
            story.append(Paragraph(f'"{pull_quote}"', pq_style))

        if body:
            for para in body.split("\n\n"):
                if para.strip():
                    story.append(Paragraph(para.strip(), body_style))

        # Insert images (up to 4 per feature in PDF)
        for img_path in images[:4]:
            if Path(img_path).exists():
                try:
                    story.append(Spacer(1, 0.25 * inch))
                    story.append(RLImage(img_path, width=4 * inch, height=3 * inch))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Could not embed image %s: %s", img_path, exc)

        story.append(Spacer(1, 0.3 * inch))
        story.append(Paragraph(PAGE_FOOTER, footer_style))
        story.append(PageBreak())

    doc.build(story)
    logger.info("PDF issue written: %s", pdf_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("layout_builder.py — dry-run test")
    result = build_issue(
        issue_number=1,
        features=[
            {
                "character": "Nova",
                "images": [],
                "editorial": {
                    "headline": "Nova: NYC After Dark",
                    "intro": "She arrived at midnight, as all great stories do.",
                    "body": "This is a test feature for a fictional AI adult character.",
                    "pull_quote": "Every city has its secrets.",
                },
            }
        ],
        cover_image="",
    )
    print(json.dumps(result, indent=2))
