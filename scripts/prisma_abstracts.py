"""Fill the missing abstracts of the records to be screened, from Semantic Scholar and then Crossref.

Reads review/prisma/data/prisma_screening_input.json and review/prisma/private/abstracts.json (both written by
prisma_prepare.py). Answers are cached by DOI or arXiv identifier in review/prisma/private/abstracts_filled.json,
so a rerun of prisma_prepare.py followed by this script makes no new requests. The abstracts of these services
may be under copyright and stay in the private folder, outside the public release.

Usage: python -I scripts/prisma_abstracts.py
"""
import html, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

PR = Path(__file__).resolve().parents[1] / "review" / "prisma"
UA = {"User-Agent": "generic-research-client/1.0", "Content-Type": "application/json"}
ABS, FILLED = PR / "private" / "abstracts.json", PR / "private" / "abstracts_filled.json"


def request(url, data=None, tries=10):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=90) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (k + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (k + 1))
    return None


def key(r):
    return ("doi:" + r["doi"]) if r.get("doi") else (("arxiv:" + r["arxiv_id"]) if r.get("arxiv_id") else None)


def main():
    recs = json.loads((PR / "data" / "prisma_screening_input.json").read_text(encoding="utf-8"))["records"]
    abstracts = json.loads(ABS.read_text(encoding="utf-8"))
    filled = json.loads(FILLED.read_text(encoding="utf-8")) if FILLED.exists() else {}
    todo = [r for r in recs if not abstracts[r["id"]]["abstract"] and key(r) and key(r) not in filled]
    print("missing abstracts with an identifier, not yet looked up:", len(todo))

    # 1) Semantic Scholar batch endpoint, up to 400 identifiers per request
    for i in range(0, len(todo), 400):
        chunk = todo[i:i + 400]
        ids = [("DOI:" + r["doi"]) if r.get("doi") else ("ARXIV:" + r["arxiv_id"]) for r in chunk]
        res = request("https://api.semanticscholar.org/graph/v1/paper/batch?fields=abstract",
                      json.dumps({"ids": ids}).encode())
        for r, p in zip(chunk, res or []):
            if p and p.get("abstract"):
                filled[key(r)] = {"source": "semantic_scholar", "abstract": p["abstract"].strip()}
        print(f"Semantic Scholar {i}: {sum(1 for r in chunk if key(r) in filled)} of {len(chunk)}")
        time.sleep(10)
    FILLED.write_text(json.dumps(filled, ensure_ascii=False), encoding="utf-8")

    # 2) Crossref for the rest; Elsevier (prefix 10.1016) deposits no abstracts there, so its DOIs are skipped
    rest = [r for r in todo if key(r) not in filled and r.get("doi") and not r["doi"].startswith("10.1016/")]
    print("Crossref lookups:", len(rest))
    for n, r in enumerate(rest):
        res = request("https://api.crossref.org/works/" + urllib.parse.quote(r["doi"]))
        ab = ((res or {}).get("message") or {}).get("abstract")
        if ab:
            ab = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", ab))).strip()
            ab = re.sub(r"^(Abstract|ABSTRACT)\s*", "", ab)
            if len(ab.split()) >= 25:
                filled[key(r)] = {"source": "crossref", "abstract": ab}
        if n % 50 == 0:
            FILLED.write_text(json.dumps(filled, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.3)
    for r in todo:  # remember misses, so reruns skip them
        filled.setdefault(key(r), {"source": "none", "abstract": ""})
    FILLED.write_text(json.dumps(filled, ensure_ascii=False), encoding="utf-8")

    n = 0
    for r in recs:
        a = abstracts[r["id"]]
        f = filled.get(key(r)) if key(r) else None
        if not a["abstract"] and f and f["abstract"]:
            abstracts[r["id"]] = {"abstract": f["abstract"], "source": f["source"]}
            n += 1
    ABS.write_text(json.dumps(abstracts, ensure_ascii=False, indent=0), encoding="utf-8")
    left = sum(1 for v in abstracts.values() if not v["abstract"])
    print(f"abstracts filled: {n}; records still without abstract: {left}")


if __name__ == "__main__":
    main()
