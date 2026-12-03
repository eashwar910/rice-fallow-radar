"""Render the interim report markdown to an editable Word document with real styles.

Same source as build_pdf.py.  Paragraphs are single Word paragraphs (no hard line breaks), headings
use Word's Heading 1/2 styles, so text pasted into another document keeps its formatting.
Verdana 11pt body at 1.5 spacing, 14pt bold headings, 11pt bold subheadings.
Usage: python3.11 reports/build_docx.py [in.md] [out.docx]
"""

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from markdown_it import MarkdownIt

FONT, MONO = "Verdana", "Courier New"
CAPTION = re.compile(r"(Table|Figure) \d+")


def set_font(style_or_run, name, size=None, bold=None):
    f = style_or_run.font
    f.name, f.color.rgb = name, RGBColor(0, 0, 0)
    if size:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    # Heading styles name theme fonts, which beat font.name: pin all four slots explicitly
    rpr = style_or_run.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    for k in list(rfonts.attrib):
        if k.endswith("Theme"):
            del rfonts.attrib[k]
    for slot in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(qn(f"w:{slot}"), name)


def setup_styles(doc):
    normal = doc.styles["Normal"]
    set_font(normal, FONT, 11)
    pf = normal.paragraph_format
    pf.line_spacing, pf.space_before, pf.space_after = 1.5, Pt(0), Pt(8)
    for name, size, before in (("Heading 1", 14, 18), ("Heading 2", 11, 12)):
        st = doc.styles[name]
        set_font(st, FONT, size, bold=True)
        st.font.italic = False
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(before), Pt(6)
        st.paragraph_format.line_spacing = 1.5
    for name in ("List Bullet", "List Number"):
        set_font(doc.styles[name], FONT)
    set_font(doc.styles["Caption"], FONT, 9.5, bold=False)  # only the "Table 3:" label is bold
    doc.styles["Caption"].font.italic = False
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(24)
    sec.top_margin, sec.bottom_margin = Mm(24), Mm(22)


def field(par, instr):
    """Insert a Word field (PAGE, TOC ...); Word fills it in when fields are updated."""
    for kind, text in (("begin", None), (None, instr), ("separate", None), ("end", None)):
        r = par.add_run()
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r._r.append(el)


def restart_numbering(doc):
    """Give this numbered list its own w:num so it starts again at 1."""
    numbering = doc.part.numbering_part.element
    style_num = doc.styles["List Number"].element.pPr.numPr.numId.val
    abstract = numbering.num_having_numId(style_num).abstractNumId.val
    num = numbering.add_num(abstract)
    ov = OxmlElement("w:lvlOverride")
    ov.set(qn("w:ilvl"), "0")
    so = OxmlElement("w:startOverride")
    so.set(qn("w:val"), "1")
    ov.append(so)
    num.append(ov)
    return num.numId


def use_num(par, num_id):
    numpr = par._p.get_or_add_pPr().get_or_add_numPr()
    numpr.get_or_add_ilvl().val = 0
    numpr.get_or_add_numId().val = num_id


def centred(par):
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return par


def natural_width(path: Path) -> Mm:
    """Figures at the size matplotlib drew them (200 dpi), capped at the text width."""
    w = int.from_bytes(path.read_bytes()[16:20], "big")  # PNG IHDR width
    return Mm(min(w / 200 * 25.4, 162))


def add_inline(par, tok, size=None, caption=False):
    bold = italic = False
    for c in tok.children:
        t = c.type
        if t == "strong_open":
            bold = True
        elif t == "strong_close":
            bold = False
        elif t == "em_open":
            italic = True
        elif t == "em_close":
            italic = False
        elif t in ("text", "code_inline", "html_inline", "softbreak"):
            text = " " if t == "softbreak" else c.content
            if caption and bold:
                text = text.rstrip(".") + ":"  # "Figure 3." / "Table 3" -> "Figure 3:"
            if not text:
                continue
            r = par.add_run(text)
            r.bold = bold or None
            r.italic = (italic and not caption) or None
            if t == "code_inline":
                r.font.name = MONO
            if size:
                r.font.size = Pt(size)
        elif t == "hardbreak":
            par.add_run().add_break()


def title_page(doc, html, base):
    def cls(name):
        return re.search(rf'class="{name}">(.*?)</p>', html, re.S)[1].replace("&ndash;", "–")

    logo = re.search(r'<img class="logo" src="([^"]+)"', html)[1]
    p = centred(doc.add_paragraph())
    p.paragraph_format.space_after = Pt(48)
    p.add_run().add_picture(str(base / logo), width=Mm(70))
    for text, size, bold, italic, after in (
        (cls("module"), 13, False, False, 24),
        (cls("kind"), 22, True, False, 18),
        (cls("title"), 13, False, True, 36),
    ):
        p = centred(doc.add_paragraph())
        p.paragraph_format.space_after = Pt(after)
        r = p.add_run(text)
        r.font.size, r.bold, r.italic = Pt(size), bold or None, italic or None
    rows = re.findall(r"<tr><th>(.*?)</th><td>(.*?)</td></tr>", html)
    tbl = doc.add_table(rows=0, cols=2, style="Table Grid")
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, v in rows:
        cells = tbl.add_row().cells
        cells[0].paragraphs[0].add_run(k).bold = True
        cells[1].paragraphs[0].add_run(v)
        for c in cells:
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
            c.paragraphs[0].runs[0].font.size = Pt(10)
    p = centred(doc.add_paragraph(cls("date")))
    p.paragraph_format.space_before = Pt(60)
    p.add_run().add_break(WD_BREAK.PAGE)


def contents(doc):
    doc.add_paragraph("Contents", style="Heading 1").paragraph_format.page_break_before = True
    p = doc.add_paragraph()
    field(p, 'TOC \\o "1-2" \\h \\z \\u')
    p.add_run("Right-click here and choose Update Field to build the contents.").italic = True
    # Word offers to refresh the contents (and page numbers) when the file is opened
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    doc.settings.element.append(upd)


def build(src: Path, dst: Path):
    doc = Document()
    setup_styles(doc)
    footer = doc.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field(footer, "PAGE")
    doc.sections[0].different_first_page_header_footer = True  # no number on the title page

    toks = MarkdownIt("commonmark").enable("table").parse(src.read_text())
    i, section, num_id, last_item = 0, "", None, None
    while i < len(toks):
        tok = toks[i]
        t = tok.type
        if t == "html_block":
            if "titlepage" in tok.content:
                title_page(doc, tok.content, src.parent)
            elif "<!-- TOC -->" in tok.content:
                contents(doc)
        elif t == "heading_open":
            section = toks[i + 1].content
            level = 1 if tok.tag == "h2" else 2
            p = doc.add_paragraph(section, style=f"Heading {level}")
            if section == "Abstract":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if level == 1 and re.match(r"(1\.|References|Appendix A)", section):
                p.paragraph_format.page_break_before = True
            i += 2
        elif t == "ordered_list_open":
            num_id = restart_numbering(doc)
        elif t == "list_item_open":
            last_item = tok
        elif t == "paragraph_open":
            inline = toks[i + 1]
            kids = [c for c in inline.children if c.type != "text" or c.content]
            if last_item is not None:  # first paragraph of a list item
                ordered = last_item.markup in (".", ")")
                p = doc.add_paragraph(style="List Number" if ordered else "List Bullet")
                if ordered:
                    use_num(p, num_id)
                p.paragraph_format.space_after = Pt(4)
                add_inline(p, inline)
                last_item = None
            elif len(kids) == 1 and kids[0].type == "image":
                img = src.parent / kids[0].attrs["src"]
                p = centred(doc.add_paragraph())
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.line_spacing = 1.0
                p.add_run().add_picture(str(img), width=natural_width(img))
            elif kids and kids[0].type == "strong_open" and CAPTION.match(kids[1].content):
                p = centred(doc.add_paragraph(style="Caption"))
                p.paragraph_format.keep_with_next = kids[1].content.startswith("Table")
                add_inline(p, inline, size=9.5, caption=True)
            else:
                p = doc.add_paragraph()
                if section == "References":
                    pf = p.paragraph_format
                    pf.left_indent, pf.first_line_indent = Mm(10), Mm(-10)
                add_inline(p, inline)
            i += 2
        elif t == "table_open":
            j = i
            while toks[j].type != "table_close":
                j += 1
            rows, row = [], None
            for k in toks[i:j]:
                if k.type == "tr_open":
                    row = []
                    rows.append(row)
                elif k.type == "inline":
                    row.append(k)
            tbl = doc.add_table(rows=len(rows), cols=len(rows[0]), style="Table Grid")
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            for r, cells in enumerate(rows):
                for c, inline in enumerate(cells):
                    p = tbl.cell(r, c).paragraphs[0]
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = 1.15
                    add_inline(p, inline, size=8.5)
                    if r == 0:
                        for run in p.runs:
                            run.bold = True
            hdr = OxmlElement("w:tblHeader")  # header row repeats if the table spans pages
            tbl.rows[0]._tr.get_or_add_trPr().append(hdr)
            doc.add_paragraph().paragraph_format.space_after = Pt(0)
            i = j
        elif t == "fence":
            head, _, body = tok.content.partition("\n")
            m = re.match(r"(Algorithm \d+)\s+(.*)", head)
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_after = Pt(2)
            if m:
                p.add_run(m[1] + ": ").bold = True
                p.add_run(m[2])
            else:
                body = tok.content
            p = doc.add_paragraph()
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.left_indent = Mm(4)
            for n, line in enumerate(body.rstrip("\n").split("\n")):
                r = p.add_run(line)
                r.font.name, r.font.size = MONO, Pt(8.5)
                if n < body.rstrip("\n").count("\n"):
                    r.add_break()  # code keeps its own lines
        i += 1
    doc.save(dst)
    print("wrote", dst)


if __name__ == "__main__":
    src = Path(
        sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("interim_report_draft.md")
    )
    build(src, Path(sys.argv[2] if len(sys.argv) > 2 else src.with_suffix(".docx")).resolve())
