#!/usr/bin/env python3
"""Render CV / cover-letter markdown sources to DOCX.

Usage:
    python3 app/render_docx.py "outputs/<Company> - <Role>"   # a folder
    python3 app/render_docx.py path/to/cv_acme_analyst.md      # one file

Each source produces a .docx beside it, named for the deliverable rather than
for the source: a cv_*.md in "outputs/<Company> - <Role>/" renders to
CV_<Company>_<Role>_<INITIALS>.docx and a cl_*.md to
CoverLetter_<Company>_<Role>_<INITIALS>.docx, with the initials taken from
config/profile.md. Contact-block tokens like {{NAME}} and {{EMAIL}} are filled
in from config.load_profile() before rendering. Font is Garamond; Word
substitutes a serif if Garamond is not installed on the reader's machine.
"""

from __future__ import annotations

import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

try:
    from .config import load_profile
    from .md_parse import find_sources, output_path, parse_markdown, substitute_tokens
except ImportError:  # running directly: `python3 app/render_docx.py`
    from config import load_profile
    from md_parse import find_sources, output_path, parse_markdown, substitute_tokens

FONT = "Garamond"
BODY_PT = 11
RULE_COLOR = "999999"


def _set_base_font(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(BODY_PT)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    for section in doc.sections:
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(1.5)
        section.right_margin = Cm(1.5)


def _tight(paragraph, before=0, after=4) -> None:
    pf = paragraph.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.06


def _add_bottom_border(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = p_pr.makeelement(qn("w:pBdr"), {})
    bottom = borders.makeelement(
        qn("w:bottom"),
        {
            qn("w:val"): "single",
            qn("w:sz"): "6",
            qn("w:space"): "1",
            qn("w:color"): RULE_COLOR,
        },
    )
    borders.append(bottom)
    p_pr.append(borders)


def _run(paragraph, text, *, bold=False, italic=False, size=BODY_PT, color=None):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.name = FONT
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return run


def _bullets_into(cell_or_doc, items) -> None:
    for item in items:
        p = cell_or_doc.add_paragraph(style=None)
        _tight(p, after=2)
        p.paragraph_format.left_indent = Cm(0.4)
        _run(p, "•  " + item)


def render(blocks, out_path: str) -> None:
    doc = Document()
    _set_base_font(doc)

    for block in blocks:
        kind = block[0]

        if kind == "title":
            p = doc.add_paragraph()
            _tight(p, after=2)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _run(p, block[1].upper(), bold=True, size=20)

        elif kind == "header":
            p = doc.add_paragraph()
            _tight(p, after=2)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _run(p, block[1], size=11, color="444444")

        elif kind == "rule":
            p = doc.add_paragraph()
            _tight(p, before=2, after=4)
            _add_bottom_border(p)

        elif kind == "section":
            p = doc.add_paragraph()
            _tight(p, before=6, after=3)
            _run(p, block[1].upper(), bold=True, size=12)
            _add_bottom_border(p)

        elif kind == "entry":
            p = doc.add_paragraph()
            _tight(p, before=5, after=1)
            _run(p, block[1], bold=True, size=11.5)

        elif kind == "subentry":
            p = doc.add_paragraph()
            _tight(p, before=3, after=1)
            _run(p, block[1], bold=True)

        elif kind == "italic":
            p = doc.add_paragraph()
            _tight(p, after=2)
            _run(p, block[1], italic=True, color="444444")

        elif kind == "leadin":
            p = doc.add_paragraph()
            _tight(p, after=2)
            _run(p, block[1] + ": ", bold=True)
            _run(p, block[2])

        elif kind == "bullets":
            _bullets_into(doc, block[1])

        elif kind == "twocol":
            table = doc.add_table(rows=1, cols=2)
            table.alignment = WD_TABLE_ALIGNMENT.LEFT
            table.autofit = True
            left_cell, right_cell = table.rows[0].cells
            left_cell.paragraphs[0].text = ""
            right_cell.paragraphs[0].text = ""
            _bullets_into(left_cell, block[1])
            _bullets_into(right_cell, block[2])

        elif kind == "para":
            p = doc.add_paragraph()
            _tight(p, after=4)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            _run(p, block[1])

    doc.save(out_path)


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
        out_path = output_path(src, profile, "docx")
        render(blocks, out_path)
        print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
