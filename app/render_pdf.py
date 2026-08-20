#!/usr/bin/env python3
"""Render CV / cover-letter markdown sources to PDF.

Usage:
    python3 app/render_pdf.py "outputs/<Company> - <Role>"   # a folder
    python3 app/render_pdf.py path/to/cv_acme_analyst.md      # one file

Each source produces a .pdf beside it, named for the deliverable rather than
for the source: a cv_*.md in "outputs/<Company> - <Role>/" renders to
CV_<Company>_<Role>_<INITIALS>.pdf and a cl_*.md to
CoverLetter_<Company>_<Role>_<INITIALS>.pdf, with the initials taken from
config/profile.md. Contact-block tokens like {{NAME}} and {{EMAIL}} are filled
in from config.load_profile() before rendering. The renderer uses Garamond if
a Garamond TrueType font is installed; otherwise it falls back to a built-in
serif (Times) so the PDF still renders cleanly on any machine.
"""

from __future__ import annotations

import html
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    from .config import load_profile
    from .md_parse import find_sources, output_path, parse_markdown, substitute_tokens
except ImportError:  # running directly: `python3 app/render_pdf.py`
    from config import load_profile
    from md_parse import find_sources, output_path, parse_markdown, substitute_tokens

FONT_SEARCH_DIRS = [
    "/Library/Fonts",
    "/System/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
    os.path.expanduser("~/Library/Fonts"),
    "/usr/share/fonts",
    os.path.expanduser("~/.fonts"),
]

# (logical style, list of acceptable file names)
GARAMOND_FILES = {
    "regular": ["Garamond.ttf", "EBGaramond-Regular.ttf", "EB Garamond.ttf", "AGaramondPro-Regular.ttf"],
    "bold": ["Garamond-Bold.ttf", "EBGaramond-Bold.ttf", "AGaramondPro-Bold.ttf"],
    "italic": ["Garamond-Italic.ttf", "EBGaramond-Italic.ttf", "AGaramondPro-Italic.ttf"],
    "bolditalic": ["Garamond-BoldItalic.ttf", "EBGaramond-BoldItalic.ttf", "AGaramondPro-BoldItalic.ttf"],
}


def _find_font_file(names):
    for directory in FONT_SEARCH_DIRS:
        for name in names:
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate):
                return candidate
    return None


def register_fonts():
    """Return (regular, bold, italic, bolditalic) font names actually available."""
    found = {key: _find_font_file(files) for key, files in GARAMOND_FILES.items()}
    if found["regular"] and found["bold"]:
        pdfmetrics.registerFont(TTFont("Garamond", found["regular"]))
        pdfmetrics.registerFont(TTFont("Garamond-Bold", found["bold"]))
        ital = found["italic"] or found["regular"]
        bital = found["bolditalic"] or found["bold"]
        pdfmetrics.registerFont(TTFont("Garamond-Italic", ital))
        pdfmetrics.registerFont(TTFont("Garamond-BoldItalic", bital))
        return "Garamond", "Garamond-Bold", "Garamond-Italic", "Garamond-BoldItalic"
    print("Garamond not found, using Times. See SETUP.md for installing Garamond.", file=sys.stderr)
    return "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"


REG, BOLD, ITAL, BITAL = register_fonts()
GREY = colors.HexColor("#444444")
RULE = colors.HexColor("#999999")


def styles():
    return {
        "title": ParagraphStyle("title", fontName=BOLD, fontSize=20, alignment=TA_CENTER, spaceAfter=2, leading=23),
        "header": ParagraphStyle("header", fontName=REG, fontSize=10.5, alignment=TA_CENTER, textColor=GREY, spaceAfter=2, leading=13),
        "section": ParagraphStyle("section", fontName=BOLD, fontSize=12, alignment=TA_LEFT, spaceBefore=6, spaceAfter=2, leading=14),
        "entry": ParagraphStyle("entry", fontName=BOLD, fontSize=11.5, alignment=TA_LEFT, spaceBefore=5, spaceAfter=1, leading=13),
        "subentry": ParagraphStyle("subentry", fontName=BOLD, fontSize=11, alignment=TA_LEFT, spaceBefore=3, spaceAfter=1, leading=13),
        "italic": ParagraphStyle("italic", fontName=ITAL, fontSize=11, alignment=TA_LEFT, textColor=GREY, spaceAfter=2, leading=13),
        "leadin": ParagraphStyle("leadin", fontName=REG, fontSize=11, alignment=TA_LEFT, spaceAfter=2, leading=13),
        "para": ParagraphStyle("para", fontName=REG, fontSize=11, alignment=TA_JUSTIFY, spaceAfter=4, leading=14),
        "bullet": ParagraphStyle("bullet", fontName=REG, fontSize=11, alignment=TA_LEFT, leftIndent=10, spaceAfter=2, leading=13),
    }


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def _bullet_flowables(items, st):
    return [Paragraph("&bull;&nbsp;&nbsp;" + esc(item), st["bullet"]) for item in items]


def build(blocks):
    st = styles()
    flow = []
    for block in blocks:
        kind = block[0]
        if kind == "title":
            flow.append(Paragraph(esc(block[1].upper()), st["title"]))
        elif kind == "header":
            flow.append(Paragraph(esc(block[1]), st["header"]))
        elif kind == "rule":
            flow.append(Spacer(1, 2))
            flow.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceAfter=4))
        elif kind == "section":
            flow.append(Paragraph(esc(block[1].upper()), st["section"]))
            flow.append(HRFlowable(width="100%", thickness=0.6, color=RULE, spaceAfter=3))
        elif kind == "entry":
            flow.append(Paragraph(esc(block[1]), st["entry"]))
        elif kind == "subentry":
            flow.append(Paragraph(esc(block[1]), st["subentry"]))
        elif kind == "italic":
            flow.append(Paragraph(esc(block[1]), st["italic"]))
        elif kind == "leadin":
            flow.append(Paragraph(f'<font name="{BOLD}">{esc(block[1])}: </font>{esc(block[2])}', st["leadin"]))
        elif kind == "bullets":
            flow.extend(_bullet_flowables(block[1], st))
        elif kind == "twocol":
            left = _bullet_flowables(block[1], st)
            right = _bullet_flowables(block[2], st)
            table = Table([[left, right]], colWidths=["50%", "50%"])
            table.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            flow.append(table)
        elif kind == "para":
            flow.append(Paragraph(esc(block[1]), st["para"]))
    return flow


def render(blocks, out_path: str) -> None:
    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
        title="", author="",
    )
    doc.build(build(blocks))


def main(argv) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    sources = find_sources(argv[0])
    if not sources:
        print(f"No CV or cover-letter markdown sources found in: {argv[0]}")
        return 1
    profile = load_profile()
    for src in sources:
        with open(src, encoding="utf-8") as fh:
            text = substitute_tokens(fh.read(), profile)
        blocks = parse_markdown(text)
        out_path = output_path(src, profile, "pdf")
        render(blocks, out_path)
        print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
