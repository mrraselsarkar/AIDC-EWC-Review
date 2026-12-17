"""Identification and removal before screening for the PRISMA 2020 flow diagram.

Reads the database exports in review/prisma/exports (openalex_*.csv and semscholar_*.csv from
fetch_open_search.py, arxiv_*.csv from fetch_arxiv_search.py) and
 1. looks up the host organization, document type, language and retraction flag of each record in the index
    (by its index ID, otherwise by DOI); the answers are cached in review/prisma/data/index_metadata.json,
 2. assigns each record to one publisher library through the host organization of its primary source, with
    imprints under their parent publisher (a DOI prefix is the fallback for records the index does not hold),
 3. removes, in this order, records of an ineligible document type or retracted, records not in English and
    duplicates (same DOI, same arXiv identifier or same normalized title; titles under six words must also
    share the year), keeping the published version over a preprint,
 4. writes the records left for screening to review/prisma/data/prisma_screening_input.json (no abstracts) and
    their abstracts to review/prisma/private/abstracts.json, which stays out of the public release.

Usage: python -I scripts/prisma_prepare.py [--offline]
"""
import collections, csv, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PR = ROOT / "review" / "prisma"
EXP, DATA, PRIV = PR / "exports", PR / "data", PR / "private"
CACHE = DATA / "index_metadata.json"
UA = {"User-Agent": "generic-research-client/1.0"}

KEEP_INDEX = {"article", "review", "preprint", "book-chapter", "conference-paper"}
KEEP_S2 = {"JournalArticle", "Conference", "Review", "MetaAnalysis", "Study", "CaseReport", "BookSection"}

# library groups, matched against the host organization and its parents (first match wins)
LIBRARIES = [
    ("Elsevier", ["Elsevier BV", "Elsevier"]),
    ("IEEE", ["Institute of Electrical and Electronics Engineers"]),
    ("Springer Nature", ["Springer Nature", "Springer Science+Business Media"]),
    ("MDPI", ["Multidisciplinary Digital Publishing Institute"]),
    ("Wiley", ["Wiley"]),
    ("Taylor & Francis", ["Informa", "Taylor & Francis"]),
    ("SAGE", ["SAGE Publishing"]),
    ("IOP Publishing", ["IOP Publishing", "Institute of Physics"]),
    ("AIP Publishing", ["American Institute of Physics"]),
    ("IET", ["Institution of Engineering and Technology"]),
    ("ACM", ["Association for Computing Machinery"]),
]
REPO = "Repositories and preprint servers"
# fallback for records the index does not hold: DOI prefix of the registrant
PREFIX = {"10.1016": "Elsevier", "10.1109": "IEEE", "10.23919": "IEEE", "10.1007": "Springer Nature",
          "10.1038": "Springer Nature", "10.1186": "Springer Nature", "10.3390": "MDPI", "10.1002": "Wiley",
          "10.1111": "Wiley", "10.1155": "Wiley", "10.1080": "Taylor & Francis", "10.1177": "SAGE",
          "10.1088": "IOP Publishing", "10.1063": "AIP Publishing", "10.1049": "IET", "10.1145": "ACM",
          "10.48550": REPO, "10.5281": REPO, "10.2139": REPO, "10.21203": REPO, "10.36227": REPO,
          "10.20944": REPO, "10.31219": REPO, "10.22541": REPO, "10.1101": REPO}


def get_json(url, tries=8):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403, 429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(min(60, 2 * 2 ** k))
    raise RuntimeError("no answer from " + url[:120])


def slim(w):
    loc = w.get("primary_location") or {}
    s = loc.get("source") or {}
    return {"found": True, "id": w["id"].rsplit("/", 1)[-1], "doi": norm_doi(w.get("doi")), "type": w.get("type"),
            "language": w.get("language"), "is_retracted": bool(w.get("is_retracted")),
            "source_type": s.get("type"), "source_name": s.get("display_name"),
            "host": s.get("host_organization_name"), "lineage": s.get("host_organization_lineage_names") or []}


def lookup(keys, field, cache):
    """Fetch index metadata for W ids (field 'openalex') or DOIs (field 'doi') not yet in the cache."""
    todo = [k for k in keys if (("W:" if field == "openalex" else "doi:") + k) not in cache]
    todo = [k for k in todo if "|" not in k and "," not in k]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"filter": f"{field}:" + "|".join(chunk), "per-page": 100,
             "select": "id,doi,type,language,is_retracted,primary_location"})
        got = {}
        for w in get_json(url).get("results", []):
            m = slim(w)
            got[m["id"] if field == "openalex" else m["doi"]] = m
        for k in chunk:
            key = k if field == "openalex" else k.lower()
            cache[("W:" if field == "openalex" else "doi:") + k] = got.get(key, {"found": False})
        print(f"  {field}: {min(i + 50, len(todo))}/{len(todo)}", flush=True)
        time.sleep(0.2)


def norm_doi(d):
    d = (d or "").strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", d) or None


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def library(r):
    m = r["meta"]
    if r["db"] == "arxiv":
        return REPO
    if m.get("found"):
        if m.get("source_type") == "repository":
            return REPO
        names = set(m.get("lineage") or []) | {m.get("host")}
        for lib, keys in LIBRARIES:
            if names & set(keys):
                return lib
        if m.get("host"):
            return "Other publishers"
        # the index names no host organization: the registrant of the DOI decides
        if r["doi"] and r["doi"].split("/", 1)[0] in PREFIX:
            return PREFIX[r["doi"].split("/", 1)[0]]
        if m.get("source_type"):
            return "Other publishers"
    if r["doi"]:
        return PREFIX.get(r["doi"].split("/", 1)[0], "Other publishers")
    if r["arxiv_id"]:
        return REPO
    return "Source not recorded"


def doc_type(r):
    m = r["meta"]
    if r["db"] == "arxiv":
        return "preprint"
    if m.get("found") and m.get("type"):
        return m["type"]
    if r["db"] == "openalex":
        return r["type"] or "article"
    types = {t for t in (r["type"] or "").split(";") if t}
    if not types:
        return "unknown"
    return "s2:" + ";".join(sorted(types))


def eligible_type(r):
    t = r["doc_type"]
    if t.startswith("s2:"):
        return bool(set(t[3:].split(";")) & KEEP_S2)
    return t in KEEP_INDEX or t == "unknown"


def load_exports():
    R = []
    for f in sorted(EXP.glob("*.csv")):
        db = f.stem.split("_")[0]
        if db not in ("openalex", "semscholar", "arxiv"):
            continue
        string = int(f.stem.split("_")[1])
        for i, x in enumerate(csv.DictReader(f.open(encoding="utf-8-sig"))):
            R.append({"rid": f"{f.stem}:{i + 1}", "db": db, "string": string, "title": (x.get("title") or "").strip(),
                      "authors": x.get("authors") or "", "year": int(x["year"]) if (x.get("year") or "").isdigit() else None,
                      "venue": x.get("venue") or "", "doi": norm_doi(x.get("doi")),
                      "arxiv_id": re.sub(r"v\d+$", "", (x.get("arxiv_id") or "").strip()) or None,
                      "abstract": (x.get("abstract") or "").strip(), "type": x.get("type") or "",
                      "source_id": x.get("source_id") or ""})
    return R


def main():
    offline = "--offline" in sys.argv
    DATA.mkdir(parents=True, exist_ok=True)
    PRIV.mkdir(parents=True, exist_ok=True)
    R = load_exports()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if not offline:
        lookup(sorted({r["source_id"] for r in R if r["db"] == "openalex" and r["source_id"]}), "openalex", cache)
        CACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")
        lookup(sorted({r["doi"] for r in R if r["db"] != "openalex" and r["doi"]}), "doi", cache)
        CACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")
    for r in R:
        m = cache.get("W:" + r["source_id"]) if r["db"] == "openalex" else None
        if not (m and m.get("found")) and r["doi"]:
            m = cache.get("doi:" + r["doi"])
        r["meta"] = m or {"found": False}
        r["library"] = library(r)
        r["doc_type"] = doc_type(r)

    ident = collections.Counter(r["library"] for r in R)
    removed = {"ineligible_type": [], "not_english": [], "duplicate": []}
    left = []
    for r in R:
        if not eligible_type(r) or r["meta"].get("is_retracted"):
            removed["ineligible_type"].append({"rid": r["rid"], "type": "retracted" if r["meta"].get("is_retracted")
                                               else r["doc_type"], "title": r["title"]})
        elif r["meta"].get("language") not in ("en", None):
            removed["not_english"].append({"rid": r["rid"], "language": r["meta"]["language"], "title": r["title"]})
        else:
            left.append(r)

    parent = {r["rid"]: r["rid"] for r in left}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    groups = collections.defaultdict(list)
    for r in left:
        t = norm_title(r["title"])
        groups[("t", t) if len(t.split()) >= 6 else ("t", t, r["year"])].append(r)
        if r["doi"]:
            groups[("d", r["doi"])].append(r)
        if r["arxiv_id"]:
            groups[("a", r["arxiv_id"])].append(r)
    for g in groups.values():
        for r in g[1:]:
            parent[find(r["rid"])] = find(g[0]["rid"])
    clusters = collections.defaultdict(list)
    for r in left:
        clusters[find(r["rid"])].append(r)

    def quality(r):
        return (r["doc_type"] != "preprint", r["library"] != REPO, r["meta"].get("found", False),
                bool(r["abstract"]), r["db"] == "openalex")
    kept = []
    for c in clusters.values():
        c.sort(key=quality, reverse=True)
        k = dict(c[0])
        k["abstract"] = next((x["abstract"] for x in c if x["abstract"]), "")
        k["found_by"] = sorted({x["db"] for x in c})
        k["strings"] = sorted({x["string"] for x in c})
        kept.append(k)
        for r in c[1:]:
            removed["duplicate"].append({"rid": r["rid"], "kept": c[0]["rid"], "title": r["title"]})

    kept.sort(key=lambda r: (r["db"], r["rid"]))
    out, abstracts = [], {}
    for i, r in enumerate(kept):
        pid = f"P{i + 1:04d}"
        abstracts[pid] = {"abstract": r["abstract"], "source": "search" if r["abstract"] else "none"}
        out.append({"id": pid, "rid": r["rid"], "index_id": r["meta"].get("id"), "doi": r["doi"],
                    "arxiv_id": r["arxiv_id"], "title": r["title"], "authors": r["authors"], "year": r["year"],
                    "type": r["doc_type"], "library": r["library"], "venue": r["venue"] or r["meta"].get("source_name"),
                    "found_by": r["found_by"], "strings": r["strings"]})
    summary = {
        "identified": len(R),
        "identified_by_database": dict(collections.Counter(r["db"] for r in R)),
        "identified_by_library": dict(ident.most_common()),
        "index_metadata_found": sum(1 for r in R if r["meta"].get("found")),
        "removed_ineligible_type": len(removed["ineligible_type"]),
        "removed_ineligible_type_by_type": dict(collections.Counter(x["type"] for x in removed["ineligible_type"]).most_common()),
        "removed_not_english": len(removed["not_english"]),
        "removed_not_english_by_language": dict(collections.Counter(x["language"] for x in removed["not_english"]).most_common()),
        "removed_duplicates": len(removed["duplicate"]),
        "screened": len(out),
        "screened_by_library": dict(collections.Counter(x["library"] for x in out).most_common()),
        "screened_without_abstract": sum(1 for v in abstracts.values() if not v["abstract"]),
    }
    (DATA / "prisma_screening_input.json").write_text(json.dumps(
        {"summary": summary, "removed": removed, "records": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    (PRIV / "abstracts.json").write_text(json.dumps(abstracts, ensure_ascii=False, indent=0), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
