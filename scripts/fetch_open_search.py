"""Run the open-database arms of the PRISMA search and save them where prisma_screen.py reads them.

Sources (Table 2 of sections/02_methodology.tex):
  OpenAlex          title_and_abstract.search, 2018-01-01 on, language English, type article or review
  Semantic Scholar  /paper/search/bulk (title and abstract), year 2018 on, no type filter
String 1 = (A) AND (B) AND (C); string 2 = (A) AND (C) AND (D). The term lists of blocks A to C come
from scripts/fetch_arxiv_search.py; block D is defined here. Neither API supports truncation, so every
truncated term of Table 2 is spelled out in singular and plural.

Writes review/prisma/exports/openalex_1.csv, openalex_2.csv, semscholar_1.csv, semscholar_2.csv
(title, authors, year, venue, doi, arxiv_id, abstract, source_id, type) and appends the query, date
and count of each search to review/prisma/search_log.md. Run it on the same day as
scripts/fetch_arxiv_search.py:  python -I scripts/fetch_open_search.py
No e-mail address or personal detail is sent; requests carry a generic User-Agent.
"""
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_arxiv_search import A, B, C  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "review" / "prisma" / "exports"
LOG = ROOT / "review" / "prisma" / "search_log.md"
UA = "prisma-search/1.0 (literature review; python urllib)"
D = ["heatwave", "heatwaves", '"heat wave"', '"heat waves"', '"extreme heat"', '"climate extreme"',
     '"climate extremes"', '"compound event"', '"compound events"', "drought", "droughts", '"water stress"',
     '"water restriction"', '"water restrictions"', '"grid stress"']
STRINGS = {1: (A, B, C), 2: (A, C, D)}
COLS = ["title", "authors", "year", "venue", "doi", "arxiv_id", "abstract", "source_id", "type"]


def get(url, tries=8):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403, 429, 500, 502, 503, 504):   # OpenAlex sends 401 when throttling
                raise
            print(f"  HTTP {e.code}; remaining {e.headers.get('X-RateLimit-Remaining')}, "
                  f"required {e.headers.get('X-RateLimit-Credits-Required')}: {e.read()[:200]!r}")
        except Exception:
            pass
        time.sleep(min(60, 5 * (i + 1)))
    raise SystemExit("no answer from " + url[:120])


# ------------------------------------------------------------------ OpenAlex
def oa_query(blocks):
    return " AND ".join("(" + " OR ".join(b) + ")" for b in blocks)


def oa_abstract(inv):
    if not inv:
        return ""
    pos = {}
    for word, idx in inv.items():
        for i in idx:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def openalex(n):
    q = oa_query(STRINGS[n])
    filt = f"title_and_abstract.search:{q},from_publication_date:2018-01-01,language:en,type:article|review"
    sel = "id,doi,display_name,publication_year,authorships,primary_location,abstract_inverted_index,type,ids"
    # Page-number paging (cursor paging past page 1 needs an API key; page paging reaches 10,000 records).
    rows, seen, page, total = [], set(), 1, None
    while total is None or (page - 1) * 200 < total:
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"filter": filt, "per-page": 200, "page": page, "select": sel, "sort": "publication_date:asc"})
        d = get(url)
        total = d["meta"]["count"] if total is None else total
        page += 1
        for w in d["results"]:
            if w.get("id") in seen:
                continue
            seen.add(w.get("id"))
            loc = w.get("primary_location") or {}
            src = (loc.get("source") or {}).get("display_name") or ""
            rows.append(dict(
                title=w.get("display_name") or "",
                authors="; ".join((a.get("author") or {}).get("display_name") or "" for a in w.get("authorships") or []),
                year=w.get("publication_year") or "", venue=src,
                doi=(w.get("doi") or "").replace("https://doi.org/", ""), arxiv_id="",
                abstract=oa_abstract(w.get("abstract_inverted_index")),
                source_id=w.get("id", "").rsplit("/", 1)[-1], type=w.get("type") or ""))
        if not d["results"]:
            break
        time.sleep(1)
    if len(rows) != total:
        print(f"  warning: OpenAlex reported {total} but {len(rows)} unique records arrived")
    return filt, total, rows


# ------------------------------------------------------------------ Semantic Scholar
def s2(n):
    q = " + ".join("(" + " | ".join(b) + ")" for b in STRINGS[n])
    base = {"query": q, "year": "2018-",
            "fields": "title,abstract,year,authors,externalIds,venue,publicationTypes"}
    rows, token, total = [], None, None
    while True:
        params = dict(base, **({"token": token} if token else {}))
        d = get("https://api.semanticscholar.org/graph/v1/paper/search/bulk?" + urllib.parse.urlencode(params))
        total = d.get("total") if total is None else total
        for p in d.get("data") or []:
            ext = p.get("externalIds") or {}
            rows.append(dict(
                title=p.get("title") or "", authors="; ".join(a.get("name") or "" for a in p.get("authors") or []),
                year=p.get("year") or "", venue=p.get("venue") or "", doi=ext.get("DOI") or "",
                arxiv_id=ext.get("ArXiv") or "", abstract=p.get("abstract") or "",
                source_id=p.get("paperId") or "", type=";".join(p.get("publicationTypes") or [])))
        token = d.get("token")
        if not token:
            break
        time.sleep(3)
    return q, total, rows


def save(name, rows):
    EXP.mkdir(parents=True, exist_ok=True)
    with (EXP / name).open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)


def main():
    today = date.today().isoformat()
    log = []
    for n in (1, 2):
        filt, total, rows = openalex(n)
        save(f"openalex_{n}.csv", rows)
        print(f"OpenAlex string {n}: {total} reported, {len(rows)} saved")
        log.append(f"## OpenAlex, string {n}, {today}\n\n- API filter: `{filt}`\n"
                   f"- {total} hits reported, {len(rows)} records saved to `exports/openalex_{n}.csv`.\n")
        q, total, rows = s2(n)
        save(f"semscholar_{n}.csv", rows)
        print(f"Semantic Scholar string {n}: {total} reported, {len(rows)} saved")
        log.append(f"## Semantic Scholar, string {n}, {today}\n\n- Bulk search query: `{q}`; year 2018 on; no "
                   f"type filter (many records carry no type)\n"
                   f"- {total} hits reported, {len(rows)} records saved to `exports/semscholar_{n}.csv`.\n")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(log))
    print("logged in", LOG)


if __name__ == "__main__":
    main()
