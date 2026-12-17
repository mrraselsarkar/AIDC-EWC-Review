"""Merge the screening decisions and count everything for the PRISMA flow diagram, the map table and the text.

Inputs
  review/prisma/data/prisma_screening_input.json   records left for screening (prisma_prepare.py)
  review/prisma/private/abstracts.json             abstracts and their source (prisma_prepare.py, prisma_abstracts.py)
  review/prisma/screen_out/b??_p??.jsonl           decisions of the screening runs (protocol: review/prisma/protocol)
  review/prisma/screen_out/v_p??.jsonl             blind second screening of a random sample of 300 records
  build/main/main.bbl, references.bib              works cited in the review
Outputs
  review/prisma/data/prisma_screening_decisions.json  one row per screened record with decision, reason and codes
  review/prisma/results/prisma_summary.json           every count used in the flow diagram, the map table and the text
  sections/prisma_counts.tex                          the same counts as LaTeX macros

Usage: python -I scripts/prisma_analyse.py
"""
import collections, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_references import parse_bib, plain  # noqa: E402
from prisma_prepare import load_exports, norm_doi, norm_title  # noqa: E402

PR = ROOT / "review" / "prisma"
DATA, RES, OUT = PR / "data", PR / "results", PR / "screen_out"
YEARS = list(range(2018, 2027))
FAMILIES = ["genai", "rl", "mpc_twin", "ml", "footprint", "extremes"]
GREY_TYPES = {"techreport", "misc", "online", "manual", "standard", "report", "electronic", "unpublished"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def load(pattern):
    rows = {}
    for f in sorted(OUT.glob(pattern)):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                d = json.loads(ln)
                rows[d["id"].strip()] = d
    return rows


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def wilson(k, n, z=1.959964):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(100 * (c - h), 1), round(100 * (c + h), 1)


def search_date():
    log = (PR / "search_log.md").read_text(encoding="utf-8")
    dates = re.findall(r"^## .*?(\d{4})-(\d{2})-(\d{2})", log, re.M)
    y, m, d = max(dates)
    return f"{y}-{m}-{d}", f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def main():
    inp = json.loads((DATA / "prisma_screening_input.json").read_text(encoding="utf-8"))
    recs, summ = inp["records"], inp["summary"]
    abstracts = json.loads((PR / "private" / "abstracts.json").read_text(encoding="utf-8"))
    dec = load("b??_p??.jsonl")
    ids = {r["id"] for r in recs}
    missing, unknown = ids - set(dec), set(dec) - ids
    if missing or unknown:
        sys.exit(f"decisions missing for {len(missing)} records, unknown ids {len(unknown)}")
    rows = []
    for r in recs:
        d = dec[r["id"]]
        rows.append({**{k: r[k] for k in ("id", "rid", "index_id", "doi", "arxiv_id", "title", "year", "type",
                                          "library", "venue", "found_by")},
                     "abstract_source": abstracts[r["id"]]["source"],
                     **{k: d[k] for k in ("decision", "reason", "kind", "family", "energy", "water", "carbon",
                                          "extremes", "validation", "note")}})
    (DATA / "prisma_screening_decisions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    inc = [x for x in rows if x["decision"] == "include"]
    prim = [x for x in inc if x["kind"] == "primary"]
    rev = [x for x in inc if x["kind"] == "review"]
    iso, text = search_date()
    S = {"search_date": iso, "search_date_text": text, **summ}
    S["abstract_source"] = dict(collections.Counter(x["abstract_source"] for x in rows))
    S["screened_title_only"] = S["abstract_source"].get("none", 0)
    S["excluded"] = len(rows) - len(inc)
    S["excluded_by_reason"] = dict(collections.Counter(x["reason"] for x in rows if x["decision"] == "exclude"))
    S["included"], S["included_primary"], S["included_reviews"] = len(inc), len(prim), len(rev)
    S["included_by_library"] = dict(collections.Counter(x["library"] for x in inc).most_common())

    def resources(xs):
        return {"n": len(xs), "energy": sum(1 for x in xs if x["energy"]), "water": sum(1 for x in xs if x["water"]),
                "carbon": sum(1 for x in xs if x["carbon"]),
                "all_three": sum(1 for x in xs if x["energy"] and x["water"] and x["carbon"]),
                "water_and_carbon": sum(1 for x in xs if x["water"] and x["carbon"]),
                "extremes": sum(1 for x in xs if x["extremes"]),
                "field": sum(1 for x in xs if x["validation"] == "field"),
                "experiment": sum(1 for x in xs if x["validation"] == "experiment"),
                "none": sum(1 for x in xs if x["validation"] == "none")}
    S["map_primary_by_family"] = {f: resources([x for x in prim if x["family"] == f]) for f in FAMILIES}
    S["map_primary_all"] = resources(prim)
    S["map_primary_by_year"] = {str(y): sum(1 for x in prim if x["year"] == y) for y in YEARS}
    S["map_reviews_by_year"] = {str(y): sum(1 for x in rev if x["year"] == y) for y in YEARS}
    S["map_primary_extremes_field"] = sum(1 for x in prim if x["extremes"] and x["validation"] == "field")
    S["map_primary_water_field"] = sum(1 for x in prim if x["water"] and x["validation"] == "field")
    S["map_primary_ai"] = sum(1 for x in prim if x["family"] in FAMILIES[:4])
    S["map_primary_ai_extremes"] = sum(1 for x in prim if x["extremes"] and x["family"] in FAMILIES[:4])
    S["map_primary_ai_water"] = sum(1 for x in prim if x["water"] and x["family"] in FAMILIES[:4])
    S["reviews_by_family"] = dict(collections.Counter(x["family"] for x in rev))
    S["primary_with_abstract"] = sum(1 for x in prim if x["abstract_source"] != "none")

    # blind second screening of the random sample
    val = load("v_p??.jsonl")
    if val:
        a, b, fa, fb = [], [], [], []
        for i, v in sorted(val.items()):
            a.append(dec[i]["decision"]); b.append(v["decision"])
            if dec[i]["decision"] == v["decision"] == "include":
                fa.append(dec[i]["family"]); fb.append(v["family"])
        agree, fagree = sum(x == y for x, y in zip(a, b)), sum(x == y for x, y in zip(fa, fb))
        S["validation"] = {"n": len(a), "decision_agreement": agree, "decision_pct": round(100 * agree / len(a), 1),
                           "decision_wilson95": wilson(agree, len(a)), "decision_kappa": round(kappa(a, b), 2),
                           "both_include": len(fa), "family_agreement": fagree,
                           "family_pct": round(100 * fagree / len(fa), 1) if fa else None,
                           "family_kappa": round(kappa(fa, fb), 2) if fa else None,
                           "first_include": a.count("include"), "second_include": b.count("include")}

    # works cited in the review: in the map, found by the search but not in the map, or from other methods
    cited = re.findall(r"\\bibitem\{([^}]+)\}", (ROOT / "build" / "main" / "main.bbl").read_text(encoding="utf-8"))
    bib = parse_bib((ROOT / "references.bib").read_text(encoding="utf-8"))
    kept_of = {r["rid"]: r["id"] for r in recs}
    for x in inp["removed"]["duplicate"]:
        kept_of[x["rid"]] = kept_of.get(x["kept"])
    by_doi, by_ax, by_title = {}, {}, {}
    for r in load_exports():
        for idx, k in ((by_doi, r["doi"]), (by_ax, r["arxiv_id"]), (by_title, norm_title(r["title"]))):
            if k:
                idx.setdefault(k, r["rid"])
    status = {x["id"]: x["decision"] for x in rows}
    in_map, found_excluded, removed_before, other = [], [], [], []
    for k in cited:
        e = bib.get(k, {})
        doi = norm_doi(e.get("doi"))
        ax = (e.get("eprint") or "").strip() or None
        t = norm_title(plain(e.get("title", "")))
        rid = (doi and by_doi.get(doi)) or (ax and by_ax.get(ax)) or (t and len(t.split()) >= 4 and by_title.get(t))
        if not rid:
            other.append(k)
        elif kept_of.get(rid) is None:
            removed_before.append(k)
        elif status[kept_of[rid]] == "include":
            in_map.append(k)
        else:
            found_excluded.append(k)
    outside = [k for k in cited if k not in in_map]

    def kind(k):
        e = bib.get(k, {})
        grey = e.get("type") in GREY_TYPES or not (e.get("doi") or e.get("eprint"))
        return "organizations_standards_data" if grey else "citation_searching"
    S["references_cited"] = len(cited)
    S["references_in_map"] = len(in_map)
    S["references_in_map_keys"] = in_map
    S["references_found_excluded"] = len(found_excluded)
    S["references_found_excluded_keys"] = found_excluded
    S["references_removed_before_screening_keys"] = removed_before
    S["references_not_found"] = len(other)
    S["references_other_methods"] = len(outside)
    S["references_other_methods_split"] = dict(collections.Counter(kind(k) for k in outside))
    assert S["references_cited"] == S["references_in_map"] + S["references_other_methods"]

    RES.mkdir(parents=True, exist_ok=True)
    (RES / "prisma_summary.json").write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding="utf-8")
    write_macros(S)
    show = {k: v for k, v in S.items() if not k.endswith("_keys")}
    print(json.dumps(show, indent=1))


def write_macros(S):
    def n(x):
        return f"{x:,}"
    lib, ex, m = S["identified_by_library"], S["excluded_by_reason"], S["map_primary_all"]
    fam = S["map_primary_by_family"]
    om = S["references_other_methods_split"]
    v = S.get("validation", {})
    pairs = [
        ("nSearchDate", S["search_date_text"]),
        ("nIdentified", n(S["identified"])),
        ("nIdIEEE", n(lib.get("IEEE", 0))), ("nIdElsevier", n(lib.get("Elsevier", 0))),
        ("nIdSpringer", n(lib.get("Springer Nature", 0))), ("nIdMDPI", n(lib.get("MDPI", 0))),
        ("nIdACM", n(lib.get("ACM", 0))), ("nIdRepo", n(lib.get("Repositories and preprint servers", 0))),
        ("nIdOther", n(lib.get("Other publishers", 0))),
        ("nIdIndexA", n(S["identified_by_database"].get("openalex", 0))),
        ("nIdIndexB", n(S["identified_by_database"].get("semscholar", 0))),
        ("nIdArxiv", n(S["identified_by_database"].get("arxiv", 0))),
        ("nRemType", n(S["removed_ineligible_type"])), ("nRemLang", n(S["removed_not_english"])),
        ("nDuplicates", n(S["removed_duplicates"])), ("nScreened", n(S["screened"])),
        ("nTitleOnly", n(S["screened_title_only"])),
        ("nExcluded", n(S["excluded"])), ("nExNotStudy", n(ex.get("not_study", 0))),
        ("nExNotDC", n(ex.get("not_datacenter", 0))), ("nExNoResource", n(ex.get("no_resource", 0))),
        ("nExNoAI", n(ex.get("no_ai", 0))),
        ("nIncluded", n(S["included"])), ("nPrimary", n(S["included_primary"])), ("nReviews", n(S["included_reviews"])),
        ("nMapEnergy", n(m["energy"])), ("nMapWater", n(m["water"])), ("nMapCarbon", n(m["carbon"])),
        ("nMapAllThree", n(m["all_three"])), ("nMapWaterCarbon", n(m["water_and_carbon"])),
        ("nMapExtremes", n(m["extremes"])), ("nMapField", n(m["field"])), ("nMapExperiment", n(m["experiment"])),
        ("nMapNone", n(m["none"])),
        ("nMapAI", n(S["map_primary_ai"])),
        ("nMapAIWater", n(S["map_primary_ai_water"])), ("nMapAIExtremes", n(S["map_primary_ai_extremes"])),
        ("nMapWaterField", n(S["map_primary_water_field"])),
        ("nMapExtremesField", n(S["map_primary_extremes_field"])),
        ("nFamGenAI", n(fam["genai"]["n"])), ("nFamRL", n(fam["rl"]["n"])), ("nFamMPC", n(fam["mpc_twin"]["n"])),
        ("nFamML", n(fam["ml"]["n"])), ("nFamFootprint", n(fam["footprint"]["n"])),
        ("nFamExtremes", n(fam["extremes"]["n"])),
        ("nPrimFirst", n(S["map_primary_by_year"]["2018"])), ("nPrimLastFull", n(S["map_primary_by_year"]["2025"])),
        ("nCited", n(S["references_cited"])), ("nInMap", n(S["references_in_map"])),
        ("nOtherMethods", n(S["references_other_methods"])),
        ("nCitSearch", n(om.get("citation_searching", 0))), ("nOrgs", n(om.get("organizations_standards_data", 0))),
        ("nFoundExcluded", n(S["references_found_excluded"])),
        ("nValN", n(v.get("n", 0))), ("nValAgree", n(v.get("decision_agreement", 0))),
        ("nValPct", f"{v.get('decision_pct', 0):.1f}"),
        ("nValLo", f"{(v.get('decision_wilson95') or [0, 0])[0]:.1f}"),
        ("nValHi", f"{(v.get('decision_wilson95') or [0, 0])[1]:.1f}"),
        ("nValKappa", f"{v.get('decision_kappa', 0):.2f}"),
        ("nValBothInc", n(v.get("both_include", 0))), ("nValFamAgree", n(v.get("family_agreement", 0))),
    ]
    lines = ["% Written by scripts/prisma_analyse.py from review/prisma/results/prisma_summary.json;",
             "% do not edit by hand. Rerun the script after any change to the search or the screening."]
    lines += [f"\\newcommand{{\\{k}}}{{{val}}}" for k, val in pairs]
    (ROOT / "sections" / "prisma_counts.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
