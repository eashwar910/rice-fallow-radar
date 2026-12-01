"""Body word count for the interim report: excludes title block, ToC, tables, table/figure
captions, pseudocode, figures, references and appendices.  Usage: python3 reports/wordcount.py"""

import re
import sys
from pathlib import Path

path = Path(
    sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("interim_report_draft.md")
)
text = path.read_text()
text = text[text.index("## Abstract") : text.index("## References")]
text = re.sub(r"## Table of Contents.*?(?=## 1\. Introduction)", "", text, flags=re.S)
text = re.sub(r"```.*?```", "", text, flags=re.S)
per_section, words, section = {}, 0, "Abstract"
for line in text.splitlines():
    s = line.strip()
    if s.startswith("## "):
        section = s[3:]
    if (
        not s
        or s.startswith(("|", "![", "#", "---"))
        or re.match(r"\*\*(Table|Figure) \d+", s)
        or (s.startswith("*") and s.endswith("*") and not s.startswith("**"))
    ):
        continue
    n = len(re.sub(r"[*`_]", "", s).split())
    per_section[section] = per_section.get(section, 0) + n
    words += n
for k, v in per_section.items():
    print(f"{v:5d}  {k}")
print(f"{words:5d}  TOTAL")
