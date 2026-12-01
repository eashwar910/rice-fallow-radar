"""Convert the interim report markdown to .docx (pandoc is not installed here).

Handles what the report uses: headings, paragraphs with bold/italic/code, bullet and numbered
lists, pipe tables, fenced pseudocode and images.  Needs python-docx and markdown-it-py.
Usage: python3.11 reports/md_to_docx.py [in.md] [out.docx]
"""

import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt
from markdown_it import MarkdownIt

src = Path(
    sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("interim_report_draft.md")
)
dst = Path(sys.argv[2] if len(sys.argv) > 2 else src.with_suffix(".docx"))
tokens = MarkdownIt("commonmark").enable("table").parse(src.read_text())

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)


def add_inline(par, tok):
    bold = italic = False
    for c in tok.children or []:
        if c.type == "strong_open":
            bold = True
        elif c.type == "strong_close":
            bold = False
        elif c.type == "em_open":
            italic = True
        elif c.type == "em_close":
            italic = False
        elif c.type in ("softbreak", "hardbreak"):
            par.add_run(" ")
        elif c.type == "image":
            par.add_run().add_picture(str(src.parent / c.attrGet("src")), width=Cm(16))
        elif c.type in ("text", "code_inline"):
            r = par.add_run(c.content)
            r.bold, r.italic = bold, italic
            if c.type == "code_inline":
                r.font.name = "Consolas"


i, lists = 0, []
while i < len(tokens):
    t = tokens[i]
    if t.type == "heading_open":
        level = int(t.tag[1])
        doc.add_heading(tokens[i + 1].content, level=0 if level == 1 else level - 1)
        i += 3
        continue
    if t.type in ("bullet_list_open", "ordered_list_open"):
        lists.append("List Bullet" if t.type == "bullet_list_open" else "List Number")
    elif t.type in ("bullet_list_close", "ordered_list_close"):
        lists.pop()
    elif t.type == "paragraph_open":
        style = lists[-1] if lists else None
        add_inline(doc.add_paragraph(style=style), tokens[i + 1])
        i += 3
        continue
    elif t.type == "fence":
        p = doc.add_paragraph()
        r = p.add_run(t.content.rstrip())
        r.font.name = "Consolas"
        r.font.size = Pt(8.5)
    elif t.type == "hr":
        pass
    elif t.type == "table_open":
        rows, j = [], i
        while tokens[j].type != "table_close":
            if tokens[j].type == "tr_open":
                rows.append([])
            elif tokens[j].type == "inline":
                rows[-1].append(tokens[j])
            j += 1
        table = doc.add_table(rows=len(rows), cols=len(rows[0]))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for r, row in enumerate(rows):
            for c, cell_tok in enumerate(row):
                par = table.cell(r, c).paragraphs[0]
                add_inline(par, cell_tok)
                for run in par.runs:
                    run.font.size = Pt(9)
                    run.bold = run.bold or r == 0
        doc.add_paragraph()
        i = j
    i += 1

doc.save(dst)
print("wrote", dst)
