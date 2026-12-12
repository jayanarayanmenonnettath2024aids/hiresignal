import os
import re
import subprocess
import sys
from pathlib import Path

root = Path(r"c:/Users/JAYAN/Downloads/resume prototype/hiresignal-proto")
md_path = root / "WORKFLOW_PITCH.md"
pdf_path = root / "WORKFLOW_PITCH.pdf"

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "reportlab"])
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

text = md_path.read_text(encoding="utf-8")
lines = text.splitlines()

styles = getSampleStyleSheet()
body = ParagraphStyle(
    "BodySimple",
    parent=styles["BodyText"],
    fontName="Helvetica",
    fontSize=10,
    leading=14,
    spaceAfter=6,
)
h1 = ParagraphStyle(
    "H1Simple",
    parent=styles["Heading1"],
    fontName="Helvetica-Bold",
    fontSize=18,
    leading=22,
    spaceBefore=8,
    spaceAfter=10,
)
h2 = ParagraphStyle(
    "H2Simple",
    parent=styles["Heading2"],
    fontName="Helvetica-Bold",
    fontSize=14,
    leading=18,
    spaceBefore=6,
    spaceAfter=8,
)
h3 = ParagraphStyle(
    "H3Simple",
    parent=styles["Heading3"],
    fontName="Helvetica-Bold",
    fontSize=12,
    leading=16,
    spaceBefore=4,
    spaceAfter=6,
)
code_style = ParagraphStyle(
    "CodeSimple",
    parent=body,
    fontName="Courier",
    fontSize=9,
    leading=12,
    leftIndent=12,
)


def esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )

story = []
in_code = False
for raw in lines:
    line = raw.rstrip()

    if line.strip().startswith("```"):
        in_code = not in_code
        story.append(Spacer(1, 4))
        continue

    if in_code:
        if line.strip() == "":
            story.append(Spacer(1, 3))
        else:
            story.append(Paragraph(esc(line), code_style))
        continue

    if not line.strip():
        story.append(Spacer(1, 6))
        continue

    if line.startswith("# "):
        story.append(Paragraph(esc(line[2:].strip()), h1))
        continue
    if line.startswith("## "):
        story.append(Paragraph(esc(line[3:].strip()), h2))
        continue
    if line.startswith("### "):
        story.append(Paragraph(esc(line[4:].strip()), h3))
        continue

    if re.match(r"^\d+\.\s+", line):
        story.append(Paragraph(esc(line), body))
        continue

    if line.startswith("- "):
        story.append(Paragraph("• " + esc(line[2:].strip()), body))
        continue

    story.append(Paragraph(esc(line), body))


doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=A4,
    leftMargin=2 * cm,
    rightMargin=2 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.8 * cm,
)
doc.build(story)
print(f"PDF created: {pdf_path}")
