"""Automatic check of the reference list against Crossref, DataCite and arXiv.

For every entry of references.bib that the paper cites:
  * a DOI must resolve (Crossref, then DataCite), and its title, first author and year must match;
  * an arXiv identifier must exist, and its title, first author and year must match;
  * a journal or conference entry without a DOI is searched in Crossref by title, and a DOI is
    suggested when an exact match exists;
  * a URL must answer (a site that refuses automated requests is reported, not counted as an error);
  * required fields must be present (journal, volume or DOI for articles, booktitle for papers).

Writes review/reference_check.md (problems first) and review/reference_check.csv (every entry).
Responses are cached in build/refcheck/cache.json, so a rerun is fast; --fresh ignores the cache.
Run from the paper folder:  python scripts/check_references.py [--fresh]
"""
import csv
import difflib
import glob
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_FILE = ROOT / "build" / "refcheck" / "cache.json"
OUT_MD = ROOT / "review" / "reference_check.md"
OUT_CSV = ROOT / "review" / "reference_check.csv"
UA = "reference-check/1.0 (literature review draft; python urllib)"
TITLE_OK = 0.90          # similarity at or above this counts as the same title
TITLE_CLOSE = 0.75       # between CLOSE and OK: probably the same work, wording differs

# Differences checked by hand and kept: key -> (text of the flagged problem, reason it stands).
ACCEPTED = {
    "zippenfenig2023openmeteo": ("year 2023", "DOI registered 2023-05-25; DataCite now dates the record "
                                 "by its latest version (2024)"),
}

FRESH = "--fresh" in sys.argv
cache = {} if FRESH or not CACHE_FILE.exists() else json.loads(CACHE_FILE.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- bib parsing
def parse_bib(text):
    entries = {}
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        etype, key, i = m.group(1).lower(), m.group(2), m.end()
        depth, j = 1, i
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        body, fields, k = text[i:j - 1], {}, 0
        while True:
            fm = re.compile(r"\s*(\w+)\s*=\s*").match(body, k)
            if not fm:
                break
            name, k = fm.group(1).lower(), fm.end()
            if k < len(body) and body[k] == "{":
                depth, s = 1, k + 1
                k += 1
                while k < len(body) and depth:
                    depth += {"{": 1, "}": -1}.get(body[k], 0)
                    k += 1
                value = body[s:k - 1]
            elif k < len(body) and body[k] == '"':
                e = body.index('"', k + 1)
                value, k = body[k + 1:e], e + 1
            else:
                vm = re.compile(r"[^,]*").match(body, k)
                value, k = vm.group(0).strip(), vm.end()
            fields[name] = " ".join(value.split())
            cm = re.compile(r"\s*,").match(body, k)
            if not cm:
                break
            k = cm.end()
        entries[key] = {"type": etype, **fields}
    return entries


def cited_keys():
    keys = set()
    for f in glob.glob(str(ROOT / "sections" / "*.tex")) + glob.glob(str(ROOT / "tables" / "*.tex")):
        t = re.sub(r"(?<!\\)%.*", "", open(f, encoding="utf-8").read())
        for m in re.finditer(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}", t):
            keys |= {k.strip() for k in m.group(1).split(",") if k.strip()}
    return keys


# ---------------------------------------------------------------- text helpers
def plain(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\\[\'\"`^~=.]\s*", "", s)                 # LaTeX accents: Or{\'o} -> Oro
    s = re.sub(r"\\[uvHcdbtk]\{", "{", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\\[a-zA-Z]+\s*", " ", s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("--", "-").lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def title_sim(a, b):
    a, b = plain(a), plain(b)
    if not a or not b:
        return 0.0
    short, long_ = sorted((a, b), key=len)
    if a == b or (long_.startswith(short) and len(short) >= 0.6 * len(long_)):
        return 1.0                                          # same title, one side without subtitle
    return difflib.SequenceMatcher(None, a, b).ratio()


def first_author(bib_author):
    if not bib_author:
        return "", False
    first = re.split(r"\s+and\s+", bib_author)[0].strip()
    if first.startswith("{") and first.endswith("}"):
        return plain(first), True                          # corporate author
    fam = first.split(",")[0] if "," in first else first.split()[-1]
    return plain(fam), False


def get(url, accept="application/json"):
    if url in cache:
        return cache[url]["status"], cache[url]["body"]
    status, body = None, ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
            with urllib.request.urlopen(req, timeout=25) as r:
                status, body = r.status, r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            status = e.code
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            break
        except Exception as e:                              # timeout, DNS, TLS
            status, body = "net", str(e)[:200]
            time.sleep(2 * (attempt + 1))
    if status != "net":
        cache[url] = {"status": status, "body": body}
    return status, body


# ---------------------------------------------------------------- per-entry checks
def years_of(msg):
    ys = set()
    for k in ("issued", "published-print", "published-online", "published", "created"):
        parts = (msg.get(k) or {}).get("date-parts") or [[None]]
        if parts and parts[0] and parts[0][0]:
            ys.add(int(parts[0][0]))
    return ys


def compare(row, e, title, family, years, source):
    sim = title_sim(e.get("title", ""), title)
    row["found_title"] = title
    row["title_sim"] = f"{sim:.2f}"
    if sim < TITLE_CLOSE:
        row["problems"].append(("error", f"title differs from {source}: \"{title}\""))
    elif sim < TITLE_OK:
        row["problems"].append(("warn", f"title wording differs from {source}: \"{title}\""))
    fa, corporate = first_author(e.get("author", ""))
    if family and fa and not corporate and plain(family) != fa and plain(family) not in fa and fa not in plain(family):
        row["problems"].append(("warn", f"first author is {family} in {source}"))
    try:
        y = int(re.sub(r"\D", "", e.get("year", ""))[:4])
    except ValueError:
        y = None
    if years and y and y not in years:
        level = "warn" if min(abs(y - z) for z in years) <= 1 else "error"
        row["problems"].append((level, f"year {y} in the bib, {'/'.join(map(str, sorted(years)))} in {source}"))


def check_doi(row, e):
    doi = e["doi"].strip().removeprefix("https://doi.org/").removeprefix("http://dx.doi.org/")
    st, body = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
    if st == 200:
        msg = json.loads(body)["message"]
        authors = msg.get("author") or []
        family = authors[0].get("family") or authors[0].get("name", "") if authors else ""
        full = " ".join(msg.get("title") or [""])
        if msg.get("subtitle"):                             # Crossref keeps subtitles apart
            full += ": " + " ".join(msg["subtitle"])
        compare(row, e, full, family, years_of(msg), "Crossref")
        row["status"] = "DOI ok (Crossref)"
        cont = " ".join(msg.get("container-title") or [])
        venue = e.get("journal") or e.get("booktitle") or ""
        if cont and venue and e["type"] == "article" and title_sim(cont, venue) < 0.6:
            row["problems"].append(("warn", f"journal is \"{cont}\" in Crossref"))
        return
    if st == "net":
        row["status"] = "not checked (network)"
        return
    st2, body2 = get("https://api.datacite.org/dois/" + urllib.parse.quote(doi, safe="/"))
    if st2 == 200:
        a = json.loads(body2)["data"]["attributes"]
        creators = a.get("creators") or []
        family = creators[0].get("familyName") or creators[0].get("name", "") if creators else ""
        y = a.get("publicationYear")
        compare(row, e, " ".join(t.get("title", "") for t in (a.get("titles") or [])[:1]), family,
                {int(y)} if y else set(), "DataCite")
        row["status"] = "DOI ok (DataCite)"
        return
    row["status"] = "DOI not found"
    row["problems"].append(("error", f"DOI {doi} found in neither Crossref nor DataCite"))


def arxiv_id(e):
    for f in ("eprint", "url", "note", "howpublished", "journal"):
        m = re.search(r"(\d{4}\.\d{4,5})(v\d+)?", e.get(f, ""))
        if m and (f == "eprint" or "arxiv" in e.get(f, "").lower()):
            return m.group(1)
    return None


def check_arxiv_batch(rows):
    ids = [r["_arxiv"] for r in rows]
    found = {}
    for i in range(0, len(ids), 40):
        chunk = ids[i:i + 40]
        url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"id_list": ",".join(chunk), "max_results": len(chunk)})
        fresh = url not in cache
        st, body = get(url, accept="application/atom+xml")
        if fresh:
            time.sleep(3)                                   # arXiv asks for 3 s between calls
        if st != 200:
            continue
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for ent in ET.fromstring(body).findall("a:entry", ns):
            eid = ent.findtext("a:id", "", ns)
            m = re.search(r"abs/(\d{4}\.\d{4,5})", eid)
            if m:
                found[m.group(1)] = {
                    "title": " ".join(ent.findtext("a:title", "", ns).split()),
                    "author": (ent.find("a:author/a:name", ns).text if ent.find("a:author/a:name", ns) is not None else ""),
                    "year": int(ent.findtext("a:published", "0000", ns)[:4]),
                }
    for r in rows:
        hit = found.get(r["_arxiv"])
        if not hit:
            r["status"] = "arXiv id not found"
            r["problems"].append(("error", f"arXiv:{r['_arxiv']} returned no record"))
            continue
        r["status"] = "arXiv ok"
        fam = hit["author"].split()[-1] if hit["author"] else ""
        e = r["_entry"]
        compare(r, e, hit["title"], fam, set(), "arXiv")
        try:
            y = int(e.get("year", "0")[:4])
            if y < hit["year"]:
                r["problems"].append(("error", f"year {y} in the bib is before the arXiv posting ({hit['year']})"))
        except ValueError:
            pass


def search_crossref(row, e):
    fa, _ = first_author(e.get("author", ""))
    q = urllib.parse.urlencode({"query.bibliographic": f"{e.get('title', '')} {fa}", "rows": 3,
                                "select": "DOI,title,author,issued,container-title"})
    st, body = get("https://api.crossref.org/works?" + q)
    if st != 200:
        return
    best = None
    for it in json.loads(body)["message"].get("items", []):
        sim = title_sim(e.get("title", ""), " ".join(it.get("title") or [""]))
        fam = plain((it.get("author") or [{}])[0].get("family", ""))
        if fa and fam and fa != fam:
            continue                                        # same title by other authors: another work
        if sim >= 0.95 and (best is None or sim > best[0]):
            best = (sim, it)
    if best:
        it = best[1]
        row["problems"].append(("warn", f"no DOI in the bib; Crossref has {it['DOI']} for this title"))
        row["suggested_doi"] = it["DOI"]


def check_url(row, e):
    url = e.get("url") or (re.search(r"https?://\S+", e.get("howpublished", "") + " " + e.get("note", "")) or [None])[0]
    if not url:
        return
    url = url.rstrip("}.,")
    st, _ = get(url, accept="text/html,application/pdf,*/*")
    row["url_status"] = str(st)
    if isinstance(st, int) and 200 <= st < 300 and st != 202:
        return
    if st in (202, 401, 403, 405, 406, 429, 999):           # 202: bot check page (EUR-Lex)
        row["problems"].append(("info", f"site refused the automated request (HTTP {st}); open {url} by hand"))
    elif st == "net":
        row["problems"].append(("info", f"URL did not answer in time: {url}"))
    else:
        row["problems"].append(("error", f"URL returned HTTP {st}: {url}"))


def completeness(row, e):
    t = e["type"]
    note = (e.get("note", "") + " " + e.get("journal", "")).lower()
    if "accepted" in note or "in press" in note or "forthcoming" in note:
        row["problems"].append(("warn", "in press: add volume, article number and DOI before submission"))
    if t == "article":
        if not e.get("journal"):
            row["problems"].append(("error", "article without journal"))
        elif not (e.get("volume") or e.get("doi")) and not any(w in note for w in ("accepted", "in press")):
            row["problems"].append(("warn", "article without volume or DOI"))
    if t == "inproceedings" and not e.get("booktitle"):
        row["problems"].append(("error", "conference paper without booktitle"))
    if t in ("misc", "techreport") and not (e.get("url") or e.get("doi") or e.get("eprint") or e.get("howpublished")):
        row["problems"].append(("warn", "report or web source without URL, DOI or arXiv id"))
    if not e.get("year"):
        row["problems"].append(("error", "no year"))


def check_one(key, e):
    row = {"key": key, "type": e["type"], "title": e.get("title", ""), "status": "", "problems": [],
           "found_title": "", "title_sim": "", "suggested_doi": "", "url_status": "", "_entry": e}
    completeness(row, e)
    if e.get("doi"):
        check_doi(row, e)
    elif arxiv_id(e):
        row["_arxiv"] = arxiv_id(e)
    else:
        if e["type"] in ("article", "inproceedings"):
            search_crossref(row, e)
            row["status"] = "no identifier"
        else:
            row["status"] = "report or web page"
        check_url(row, e)
    return row


# ---------------------------------------------------------------- main
def main():
    bib = parse_bib((ROOT / "references.bib").read_text(encoding="utf-8"))
    cited = cited_keys()
    missing = sorted(cited - set(bib))
    keys = sorted(k for k in bib if k in cited)
    print(f"{len(bib)} entries, {len(cited)} cited keys, checking {len(keys)}")
    with ThreadPoolExecutor(max_workers=6) as ex:
        rows = list(ex.map(lambda k: check_one(k, bib[k]), keys))
    check_arxiv_batch([r for r in rows if r.get("_arxiv")])
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    for r in rows:
        if r["key"] in ACCEPTED:
            text, reason = ACCEPTED[r["key"]]
            r["problems"] = [("ok", f"{p[1]} (kept: {reason})") if text in p[1] else p for p in r["problems"]]

    order = {"error": 0, "warn": 1, "info": 2, "ok": 3}
    n = {lvl: sum(1 for r in rows if any(p[0] == lvl for p in r["problems"])) for lvl in order}
    statuses = {}
    for r in rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["key", "type", "status", "title_similarity", "problems", "bib_title", "found_title",
                    "suggested_doi", "url_status"])
        for r in rows:
            w.writerow([r["key"], r["type"], r["status"], r["title_sim"],
                        " | ".join(f"{a}: {b}" for a, b in r["problems"]), r["title"], r["found_title"],
                        r["suggested_doi"], r["url_status"]])

    lines = [f"# Reference check ({date.today().isoformat()})", "",
             "Written by `scripts/check_references.py`. Rerun it after any change to `references.bib`.", "",
             f"- Entries in references.bib: {len(bib)}; cited in the paper: {len(cited)}; checked: {len(keys)}",
             f"- Cited keys missing from references.bib: {', '.join(missing) if missing else 'none'}",
             f"- Uncited entries in references.bib: {len(set(bib) - cited)}",
             "- Result by entry: " + "; ".join(f"{k} {v}" for k, v in sorted(statuses.items())),
             f"- Entries with an error: {n['error']}; with a warning: {n['warn']}; to open by hand: {n['info']}", ""]
    for lvl, head in (("error", "Errors"), ("warn", "Warnings"), ("info", "Check by hand"),
                      ("ok", "Differences kept after review")):
        hit = [(r, p) for r in rows for p in r["problems"] if p[0] == lvl]
        if not hit:
            continue
        lines += [f"## {head} ({len(hit)})", "", "| Key | Problem |", "|---|---|"]
        lines += [f"| `{r['key']}` | {p[1].replace('|', '/')} |" for r, p in sorted(hit, key=lambda x: x[0]["key"])]
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[4:10]))
    print(f"report: {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
