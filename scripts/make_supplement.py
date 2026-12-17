"""Supplementary material: the PRISMA 2020 checklist of the review (Table S1), kept outside the paper.

The checklist is written by hand in supplement/prisma_checklist.tex. Its locations use \\ref to the labels of
the manuscript, which the xr package reads from build/main/main.aux, so build main.tex first.
This script compiles supplement/prisma_checklist_supplement.tex twice, checks the log and the PDF text and copies
the result to supplement/Supplement_S1_PRISMA_checklist.pdf.
Run from the paper folder:  python scripts/make_supplement.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "supplement"
SRC = OUT / "prisma_checklist_supplement.tex"
FINAL = OUT / "Supplement_S1_PRISMA_checklist.pdf"
FORBIDDEN = ["OpenAlex", "Semantic Scholar"]


def main():
    if not (ROOT / "build" / "main" / "main.aux").exists():
        sys.exit("build/main/main.aux is missing: build the manuscript first")
    for _ in range(2):
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "-output-directory=supplement",
                        "supplement/prisma_checklist_supplement.tex"], cwd=ROOT, capture_output=True)
    log = (OUT / "prisma_checklist_supplement.log").read_text(encoding="latin-1")
    errors = len(re.findall(r"(?m)^!", log))
    undefined = sorted(set(re.findall(r"Reference `([^']+)' on page \d+ undefined", log)))
    overfull = len(re.findall(r"Overfull \\hbox", log))
    pdf = OUT / "prisma_checklist_supplement.pdf"
    hits = {}
    try:
        import pymupdf
        doc = pymupdf.open(pdf)
        text = "".join(p.get_text() for p in doc)
        hits = {w: text.count(w) for w in FORBIDDEN}
        pages = doc.page_count
    except ImportError:
        pages = "?"
    FINAL.write_bytes(pdf.read_bytes())
    print(f"errors: {errors} | undefined references: {undefined or 'none'} | overfull boxes: {overfull} | "
          f"pages: {pages} | forbidden words: {hits or 'not checked (pymupdf missing)'}")
    print("written:", FINAL)
    if errors or undefined or any(hits.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
