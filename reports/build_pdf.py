"""Render the interim report markdown to a typeset PDF.

markdown-it -> HTML (+ CSS) -> headless Chrome, then PyMuPDF stamps what Chrome cannot do on its
own: contents-page numbers, running section headers, page numbers and the PDF outline.  No pandoc or
LaTeX here.  Needs markdown-it-py, PyMuPDF (fitz) and Google Chrome.
Usage: python3.11 reports/build_pdf.py [in.md] [out.pdf]
"""

import html as htmllib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import fitz
from markdown_it import MarkdownIt

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
MM = 72 / 25.4
FIGDIR = Path(__file__).parent
MARGIN = 24  # mm, left/right; must match @page below
VERDANA = "/System/Library/Fonts/Supplemental/Verdana.ttf"
VERDANA_I = "/System/Library/Fonts/Supplemental/Verdana Italic.ttf"
FONT = fitz.Font(fontfile=VERDANA)
CSS = """
@page { size: A4; margin: 24mm 24mm 22mm; }
/* Verdana 11pt, 1.5 spacing, ragged right with no hyphenation: words are never split across lines,
   so text copied out of the PDF pastes back as whole words */
html { font: 11pt/1.5 Verdana, sans-serif; color: #111; }
body { margin: 0; text-align: left; hyphens: none; }
p { margin: 0 0 0.8em; orphans: 3; widows: 3; }
a { color: inherit; text-decoration: none; }
h2, h3 { break-after: avoid; text-align: left; hyphens: none; }
h2 { font-size: 14pt; font-weight: bold; margin: 1.5em 0 0.5em; }
h3 { font-size: 11pt; font-weight: bold; margin: 1.2em 0 0.4em; }
h2.newpage { break-before: page; margin-top: 0; }
ul, ol { margin: 0.2em 0 0.7em; padding-left: 1.6em; }
li { margin-bottom: 0.25em; }
code { font: 0.86em Menlo, monospace; background: #f3f3f3; padding: 0 2px; border-radius: 2px; }

/* title page */
.titlepage { text-align: center; break-after: page; padding-top: 18mm; }
.titlepage .logo { width: 70mm; margin: 0 auto 22mm; display: block; }
.titlepage .module { font-variant: small-caps; font-size: 13pt; letter-spacing: 0.04em; margin: 0; }
.titlepage .kind { font-size: 22pt; font-weight: bold; margin: 10mm 0 6mm; }
.titlepage .title { font-style: italic; font-size: 13pt; line-height: 1.35; margin: 0 8mm 16mm;
  text-align: center; }
.titlepage table.meta { margin: 0 auto; font-size: 10pt; border: 0; }
.titlepage .meta th, .titlepage .meta td { border: 0.8px solid #444; padding: 3px 10px; }
.titlepage .meta th { white-space: nowrap; }
.titlepage .date { margin-top: 20mm; text-align: center; }

/* abstract + contents */
h2.abstract { text-align: center; font-size: 14pt; margin-top: 0; }
.abstract-body { margin: 0 6mm; }
nav.toc { break-before: page; break-after: page; }
nav.toc h2 { margin-top: 0; }
.toc-e { display: flex; align-items: baseline; margin: 0.18em 0; }
.toc-e .t { flex: none; max-width: 88%; }
.toc-e .d { flex: 1; border-bottom: 1px dotted #888; margin: 0 4px 0 6px;
  transform: translateY(-3px); }
.toc-e .n { flex: none; width: 7mm; }
.toc-2 { font-weight: bold; margin-top: 0.7em; }
.toc-3 { padding-left: 7mm; }

/* tables: booktabs style, caption above */
p.tcap { text-align: center; font-size: 9.5pt; margin: 1em 0 0.35em; break-after: avoid; }
table { border-collapse: collapse; margin: 0 auto 1.1em; font-size: 8.5pt; line-height: 1.35;
  border-top: 1.4px solid #000; border-bottom: 1.4px solid #000; text-align: left; }
th { border-bottom: 0.8px solid #000; font-weight: bold; }
th, td { padding: 3px 7px; vertical-align: top; }
tr { break-inside: avoid; }

/* figures: caption below */
figure { margin: 1em 0 1.1em; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; }
figcaption { font-size: 9.5pt; text-align: center; margin: 0.4em 6mm 0; }

/* references: ragged right with hanging indent, so long URLs don't stretch lines */
.refs p { text-align: left; font-size: 9.5pt; padding-left: 1.5em; text-indent: -1.5em;
  overflow-wrap: anywhere; margin-bottom: 0.45em; }

/* pseudocode: algorithm block with rules, like algorithm2e */
.alg { margin: 1em 0 1.1em; border-top: 1.4px solid #000; border-bottom: 1.4px solid #000;
  break-inside: avoid; }
.alg .ah { border-bottom: 0.8px solid #000; padding: 3px 2px; font-size: 9.5pt; }
.alg pre { font: 8.4pt/1.45 Menlo, monospace; margin: 0; padding: 4px 2px; white-space: pre-wrap; }
"""


def natural_width(src: str) -> str:
    """Print figures at the size matplotlib drew them (200 dpi), so font sizes stay consistent."""
    w = int.from_bytes((FIGDIR / src).read_bytes()[16:20], "big")  # PNG IHDR width
    return f"{min(w / 200 * 25.4, 162):.0f}mm"


def transform(body: str) -> tuple[str, list]:
    # table captions: **Table N** / *Title*  ->  "Table N: Title" above the table
    body = re.sub(
        r"<p><strong>Table (\d+)</strong>\s*<em>(.*?)</em></p>",
        r'<p class="tcap"><b>Table \1:</b> \2</p>',
        body,
    )
    # figures: image paragraph + "**Figure N.** *caption*"  ->  <figure> with caption below
    body = re.sub(
        r'<p><img src="([^"]+)" alt="[^"]*" ?/?></p>\s*<p><strong>Figure (\d+)\.</strong>\s*'
        r"<em>(.*?)</em></p>",
        lambda m: (
            f'<figure><img src="{m[1]}" style="width:{natural_width(m[1])}">'
            f"<figcaption><b>Figure {m[2]}:</b> {m[3]}</figcaption></figure>"
        ),
        body,
        flags=re.S,
    )

    # pseudocode: first line "Algorithm N  title" becomes the block header
    def alg(m):
        head, _, rest = m.group(1).partition("\n")
        num, title = re.match(r"(Algorithm \d+)\s+(.*)", head).groups()
        return (
            f'<div class="alg"><div class="ah"><b>{num}:</b> {title}</div><pre>{rest}</pre></div>'
        )

    body = re.sub(
        r'<pre><code class="language-text">(Algorithm .*?)</code></pre>', alg, body, flags=re.S
    )

    # headings: ids for the contents page; new pages for the major blocks
    heads = []

    def head(m):
        lvl, text = int(m.group(1)), m.group(2)
        hid = f"h{len(heads)}"
        heads.append((lvl, re.sub("<[^>]+>", "", htmllib.unescape(text)), hid))
        cls = ""
        if lvl == 2 and re.match(r"(1\.|References|Appendix A)", text):
            cls = ' class="newpage"'
        if text == "Abstract":
            cls = ' class="abstract"'
        return f'<h{lvl} id="{hid}"{cls}>{text}</h{lvl}>'

    body = re.sub(r"<h([23])>(.*?)</h\1>", head, body)
    body = body.replace("Abstract</h2>", 'Abstract</h2><div class="abstract-body">', 1)
    body = re.sub(
        r"(References</h2>)(.*?)(<h2 )",
        r'\1<div class="refs">\2</div>\3',
        body,
        count=1,
        flags=re.S,
    )
    toc = ['</div><nav class="toc"><h2>Contents</h2>']
    for lvl, text, hid in heads:
        if text != "Abstract":
            toc.append(
                f'<div class="toc-e toc-{lvl}">'
                f'<a class="t" href="#{hid}">{htmllib.escape(text)}</a>'
                f'<span class="d"></span><span class="n"></span></div>'
            )
    toc.append("</nav>")
    return body.replace("<!-- TOC -->", "\n".join(toc), 1), [h for h in heads if h[1] != "Abstract"]


def stamp(pdf: Path, heads: list) -> None:
    doc = fitz.open(pdf)
    # the contents-page links say where every heading landed
    entries, toc_pages = [], []
    for pno, page in enumerate(doc):
        # Chrome writes internal links as named destinations (h0, h1, ...)
        links = [lk for lk in page.get_links() if lk.get("nameddest", "").startswith("h")]
        if links:
            toc_pages.append(pno)
            entries += sorted(
                ((pno, lk["from"].y1, lk["page"]) for lk in links), key=lambda e: e[1]
            )
    assert len(entries) == len(heads), (len(entries), len(heads))
    outline, h2_start = [], []
    for (pno, y1, target), (lvl, text, _) in zip(entries, heads, strict=True):
        page, num, size = doc[pno], str(target + 1), 11
        x = page.rect.width - MARGIN * MM - FONT.text_length(num, size)
        page.insert_text((x, y1 - 3.5), num, fontsize=size, fontname="verd", fontfile=VERDANA)
        outline.append([lvl - 1, text, target + 1])
        if lvl == 2:
            h2_start.append((target, text))
    for pno, page in enumerate(doc):
        if pno == 0:  # title page: no number, no header
            continue
        w, h = page.rect.width, page.rect.height
        n = str(pno + 1)
        x = (w - FONT.text_length(n, 9)) / 2
        page.insert_text((x, h - 12 * MM), n, fontsize=9, fontname="verd", fontfile=VERDANA)
        sec = [t for s, t in h2_start if s <= pno]
        if sec and pno > max(toc_pages):
            page.insert_text(
                (MARGIN * MM, 15 * MM), sec[-1], fontsize=8, fontname="verdi", fontfile=VERDANA_I
            )
            page.draw_line((MARGIN * MM, 16.5 * MM), (w - MARGIN * MM, 16.5 * MM), width=0.4)
    doc.set_toc(outline)
    doc.saveIncr()


src = Path(
    sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("interim_report_draft.md")
)
dst = Path(sys.argv[2] if len(sys.argv) > 2 else src.with_suffix(".pdf")).resolve()
body, heads = transform(MarkdownIt("commonmark").enable("table").render(src.read_text()))
# <base> makes the relative figures/*.png paths resolve from the markdown's folder
html = (
    '<!doctype html><html lang="en-GB"><meta charset="utf-8">'
    f'<base href="{src.resolve().parent.as_uri()}/"><style>{CSS}</style><body>{body}</body></html>'
)
with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
    f.write(html)
subprocess.run(
    [
        CHROME,
        "--headless",
        "--no-pdf-header-footer",
        "--allow-file-access-from-files",
        f"--print-to-pdf={dst}",
        f.name,
    ],
    check=True,
    capture_output=True,
)
Path(f.name).unlink()
stamp(dst, heads)
print("wrote", dst)
