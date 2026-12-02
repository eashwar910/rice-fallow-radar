"""Render the interim report markdown to PDF: markdown-it -> HTML -> headless Chrome.

No pandoc or LaTeX here, so Chrome does the typesetting.  Needs markdown-it-py and Google Chrome.
Usage: python3.11 reports/build_pdf.py [in.md] [out.pdf]
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CSS = """
@page { size: A4; margin: 22mm 20mm; }
body { font: 11pt/1.45 Georgia, "Times New Roman", serif; color: #111; }
h1 { font-size: 18pt; } h2 { font-size: 14pt; margin-top: 1.6em; } h3 { font-size: 12pt; }
h1, h2, h3 { font-family: Helvetica, Arial, sans-serif; break-after: avoid; }
table { border-collapse: collapse; font-size: 9pt; margin: 0.6em 0; break-inside: avoid; }
th, td { border: 1px solid #bbb; padding: 3px 6px; vertical-align: top; }
th { background: #f0f0f0; }
img { max-width: 100%; display: block; margin: 0.8em auto 0.2em; }
p:has(> img) { break-inside: avoid; break-after: avoid; }
pre { font-size: 8.5pt; background: #f6f6f6; padding: 8px;
      white-space: pre-wrap; break-inside: avoid; }
code { font-size: 9pt; }
hr { border: 0; border-top: 1px solid #ccc; }
"""

src = Path(
    sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("interim_report_draft.md")
)
dst = Path(sys.argv[2] if len(sys.argv) > 2 else src.with_suffix(".pdf")).resolve()
body = MarkdownIt("commonmark").enable("table").render(src.read_text())
# <base> makes the relative figures/*.png paths resolve from the markdown's folder
html = (
    f'<!doctype html><meta charset="utf-8"><base href="{src.resolve().parent.as_uri()}/">'
    f"<style>{CSS}</style>{body}"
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
print("wrote", dst)
