"""Run the arXiv arm of the PRISMA search and save it where prisma_screen.py reads it.

The string is the arXiv row of Table 2 (sections/02_methodology.tex): abs:(A) AND abs:(B) AND abs:(C)
in cs.DC, cs.LG, cs.AI or eess.SY, submitted from 1 January 2018 to the search date. The arXiv API
has no truncation, so every truncated term of blocks A to C is spelled out in singular and plural.

Writes review/prisma/exports/arxiv_1.csv (title, authors, year, doi, arxiv_id, abstract, categories,
submitted) and appends the query, date and count to review/prisma/search_log.md.
Run it on the same day as the database searches:  python -I scripts/fetch_arxiv_search.py
"""
import csv
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "review" / "prisma" / "exports" / "arxiv_1.csv"
LOG = ROOT / "review" / "prisma" / "search_log.md"
UA = "prisma-search/1.0 (literature review; python urllib)"
PAGE = 500

A = ['"data center"', '"data centers"', '"data centre"', '"data centres"', "datacenter", "datacenters",
     "datacentre", "datacentres", "hyperscale", '"AI factory"', '"AI factories"', '"server farm"',
     '"server farms"']
B = ['"machine learning"', '"deep learning"', '"reinforcement learning"', '"foundation model"',
     '"foundation models"', '"large language model"', '"large language models"', "generative", "agentic",
     '"digital twin"', '"digital twins"', '"model predictive control"', '"neural network"',
     '"neural networks"', '"surrogate model"', '"surrogate models"']
C = ["energy", '"power usage effectiveness"', "water", '"water usage effectiveness"', "carbon", "emission",
     "emissions", '"net-zero"', '"net zero"', '"life cycle"']
CATS = ["cs.DC", "cs.LG", "cs.AI", "eess.SY"]


def block(terms, field="abs"):
    return "(" + " OR ".join(f"{field}:{t}" for t in terms) + ")"


def query(today):
    return " AND ".join([block(A), block(B), block(C), block(CATS, "cat"),
                         f"submittedDate:[201801010000 TO {today:%Y%m%d}2359]"])


def fetch(q, start):
    url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": q, "start": start, "max_results": PAGE, "sortBy": "submittedDate",
         "sortOrder": "ascending"})
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return ET.fromstring(r.read())
        except Exception:
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"arXiv API did not answer for start={start}")


def main():
    today = date.today()
    q = query(today)
    ns = {"a": "http://www.w3.org/2005/Atom", "os": "http://a9.com/-/spec/opensearch/1.1/",
          "ax": "http://arxiv.org/schemas/atom"}
    rows, seen, start, total = [], set(), 0, None
    while total is None or start < total:
        root = fetch(q, start)
        total = int(root.findtext("os:totalResults", "0", ns)) if total is None else total
        entries = root.findall("a:entry", ns)
        if not entries:                     # the API sometimes returns an empty page; retry once
            time.sleep(5)
            entries = fetch(q, start).findall("a:entry", ns)
            if not entries:
                break
        for e in entries:
            aid = e.findtext("a:id", "", ns).rsplit("/abs/", 1)[-1].split("v")[0]
            if aid in seen:
                continue
            seen.add(aid)
            rows.append({
                "title": " ".join(e.findtext("a:title", "", ns).split()),
                "authors": "; ".join(a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)),
                "year": e.findtext("a:published", "", ns)[:4],
                "doi": e.findtext("ax:doi", "", ns),
                "arxiv_id": aid,
                "abstract": " ".join(e.findtext("a:summary", "", ns).split()),
                "categories": " ".join(c.get("term") for c in e.findall("a:category", ns)),
                "submitted": e.findtext("a:published", "", ns)[:10],
            })
        start += PAGE
        print(f"  {len(rows)} of {total}")
        time.sleep(3)                       # arXiv asks for 3 s between calls

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["title"])
        w.writeheader()
        w.writerows(rows)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"\n## arXiv API, {today.isoformat()}\n\n- Query: `{q}`\n- Sorted by submission date; "
                f"{total} hits reported, {len(rows)} unique records saved to `exports/arxiv_1.csv`.\n")
    print(f"arXiv: {len(rows)} records (API reported {total}) -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
