"""Merge the two independent screening workbooks, measure agreement and settle disagreements by consensus.

Step 1  python scripts/prisma_human_merge.py A.xlsx B.xlsx
        Checks that both workbooks are complete, reports the agreement and Cohen's kappa, and writes
        Screening_Consensus.xlsx with every record that needs a joint decision: a disagreement on inclusion,
        an Unsure, or a disagreement on the exclusion reason, the study kind, the method family or the codes
        (resources, climate extremes, validation).
Step 2  python scripts/prisma_human_merge.py A.xlsx B.xlsx --consensus Screening_Consensus.xlsx
        After both reviewers have filled the Final columns of the consensus workbook, writes
          review/prisma/data/prisma_human_decisions.json      final decision, reason and codes of every record
          review/prisma/results/prisma_human_screening.json   agreement, kappa and the counts of the flow diagram
Options --out DIR writes every output to DIR instead (for tests); --interim reports agreement on the rows
        that both reviewers have finished and writes nothing.
Needs openpyxl.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
PR = ROOT / "review" / "prisma"
REASON = {"Not a study": "not_study", "Not about data centers": "not_datacenter",
          "No energy or water or carbon": "no_resource", "No AI method or AI footprint or extreme": "no_ai"}
KIND = {"Primary study": "primary", "Review": "review"}
FAMILY = {"Generative AI or agents": "genai", "Reinforcement learning": "rl",
          "Predictive control or digital twin": "mpc_twin", "Other machine learning": "ml",
          "Footprint of AI (no AI method)": "footprint", "Climate extremes (no AI method)": "extremes"}
YESNO = {"Yes": True, "No": False}
VALIDATION = {"Field": "field", "Experiment or simulation": "experiment", "None": "none"}
DECISIONS = {"Include", "Exclude", "Unsure"}
CODES = ("energy", "water", "carbon", "extremes", "validation")
COLS = {"energy": "Energy", "water": "Water", "carbon": "Carbon", "extremes": "Climate extremes",
        "validation": "Validation"}


def txt(v):
    return (str(v).strip() if v is not None else "") or None


def read_sheet(path):
    ws = load_workbook(path, read_only=True, data_only=True)["Records"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    col = {h: head.index(h) for h in head if h}
    out = collections.OrderedDict()
    for r in rows:
        if r[col["Record ID"]] is None:
            continue
        rec = {"no": r[col["No."]], "title": r[col["Title"]], "abstract": r[col["Abstract"]], "doi": r[col["DOI"]],
               "decision": txt(r[col["Decision"]]), "reason": txt(r[col["Exclusion reason"]]),
               "kind": txt(r[col["Study kind"]]), "family": txt(r[col["Method family"]]),
               "note": r[col["Note"]] or ""}
        for k, h in COLS.items():
            rec[k] = txt(r[col[h]])
        out[str(r[col["Record ID"]])] = rec
    return out


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def include_ok(kind, family, codes):
    if kind not in KIND or family not in FAMILY:
        return False
    if any(codes[k] not in YESNO for k in ("energy", "water", "carbon", "extremes")):
        return False
    if not any(YESNO[codes[k]] for k in ("energy", "water", "carbon")):
        return False
    return kind == "Review" or codes["validation"] in VALIDATION


def problems(name, recs):
    bad = []
    for r in recs.values():
        if r["decision"] not in DECISIONS:
            bad.append(f"{name} No. {r['no']}: decision missing or not in the list")
        elif r["decision"] == "Exclude" and r["reason"] not in REASON:
            bad.append(f"{name} No. {r['no']}: exclusion without a reason")
        elif r["decision"] == "Include" and not include_ok(r["kind"], r["family"], r):
            bad.append(f"{name} No. {r['no']}: inclusion with a code missing (kind, family, resources, extremes "
                       "or validation)")
    return bad


def needs_consensus(a, b):
    if "Unsure" in (a["decision"], b["decision"]) or a["decision"] != b["decision"]:
        return "decision"
    if a["decision"] == "Exclude" and a["reason"] != b["reason"]:
        return "reason"
    if a["decision"] == "Include" and a["kind"] != b["kind"]:
        return "kind"
    if a["decision"] == "Include" and a["family"] != b["family"]:
        return "family"
    if a["decision"] == "Include" and any(a[k] != b[k] for k in CODES if not (k == "validation" and a["kind"] == "Review")):
        return "codes"
    return None


def write_consensus(path, A, B, todo):
    wb = Workbook()
    ws = wb.active
    ws.title = "Consensus"
    fields = ["Decision", "Reason", "Kind", "Family", "Energy", "Water", "Carbon", "Extremes", "Validation"]
    head = (["No.", "Record ID", "Issue", "Title", "Abstract", "DOI"] + [f + " A" for f in fields]
            + [f + " B" for f in fields] + ["Final " + f.lower() for f in fields] + ["Note"])
    widths = [6, 9, 9, 45, 80, 14] + [10, 20, 12, 18, 7, 7, 7, 8, 12] * 3 + [25]
    ws.append(head)
    for j, w in enumerate(widths, start=1):
        c = ws.cell(row=1, column=j)
        ws.column_dimensions[c.column_letter].width = w
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDE7F2")

    def vals(x):
        return [x["decision"], x["reason"], x["kind"], x["family"]] + [x[k] for k in CODES]
    for rid, issue in todo:
        a, b = A[rid], B[rid]
        pre = [None] * 9
        if issue != "decision":  # the decision is agreed, so it is prefilled
            pre[0] = a["decision"]
        if issue == "codes":  # kind and family are agreed as well
            pre[2], pre[3] = a["kind"], a["family"]
        ws.append([a["no"], rid, issue, a["title"], a["abstract"], a["doi"]] + vals(a) + vals(b) + pre + [""])
        for j in (4, 5):
            ws.cell(row=ws.max_row, column=j).alignment = Alignment(wrap_text=True, vertical="top")
    last = max(ws.max_row, 2)
    first_final = 6 + 2 * 9 + 1
    lists = [["Include", "Exclude"], list(REASON), list(KIND), list(FAMILY)] + [list(YESNO)] * 4 + [list(VALIDATION)]
    for j, items in enumerate(lists):
        letter = ws.cell(row=1, column=first_final + j).column_letter
        dv = DataValidation(type="list", formula1='"' + ",".join(items) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{letter}2:{letter}{last}")
    ws.freeze_panes = ws.cell(row=2, column=first_final).coordinate
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--consensus")
    ap.add_argument("--out")
    ap.add_argument("--interim", action="store_true")
    args = ap.parse_args()
    A, B = read_sheet(args.a), read_sheet(args.b)
    if list(A) != list(B):
        sys.exit("The two workbooks hold different records or a different order of rows.")

    if args.interim:
        ids = [i for i in A if A[i]["decision"] in DECISIONS and B[i]["decision"] in DECISIONS]
        if not ids:
            sys.exit("No record has a decision from both reviewers yet.")
        da = ["Exclude" if A[i]["decision"] == "Exclude" else "Include" for i in ids]
        db = ["Exclude" if B[i]["decision"] == "Exclude" else "Include" for i in ids]
        agree = sum(x == y for x, y in zip(da, db))
        print(f"interim: {len(ids)} records by both, agreement {agree}/{len(ids)}, kappa {kappa(da, db):.2f}")
        return

    bad = problems("A", A) + problems("B", B)
    if bad:
        print(f"{len(bad)} rows need attention before the merge:")
        print("\n".join(bad[:40]))
        sys.exit(1)

    ids = list(A)
    # agreement on inclusion; Unsure counts as Include, because ambiguous records are kept by the criteria
    da = ["Exclude" if A[i]["decision"] == "Exclude" else "Include" for i in ids]
    db = ["Exclude" if B[i]["decision"] == "Exclude" else "Include" for i in ids]
    agree = sum(x == y for x, y in zip(da, db))
    k = kappa(da, db)
    todo = [(i, needs_consensus(A[i], B[i])) for i in ids]
    todo = [(i, t) for i, t in todo if t]
    print(f"{len(ids)} records; agreement on inclusion {agree}/{len(ids)} ({100 * agree / len(ids):.1f}%), "
          f"Cohen's kappa {k:.2f}; {len(todo)} records need a joint decision "
          f"({dict(collections.Counter(t for _, t in todo))})")

    out = Path(args.out) if args.out else None
    cpath = Path(args.consensus) if args.consensus else (out or Path(args.a).parent) / "Screening_Consensus.xlsx"
    if not args.consensus:
        if cpath.exists():
            sys.exit(f"{cpath} exists already; pass it with --consensus or move it away.")
        write_consensus(cpath, A, B, todo)
        print("written", cpath, "- fill the Final columns together, then rerun with --consensus")
        return

    ws = load_workbook(cpath, read_only=True, data_only=True)["Consensus"]
    rows = ws.iter_rows(values_only=True)
    head = list(next(rows))
    col = {h: head.index(h) for h in head if h}
    names = ("decision", "reason", "kind", "family") + CODES
    final = {}
    for r in rows:
        if r[col["Record ID"]] is None:
            continue
        final[str(r[col["Record ID"]])] = {n: txt(r[col["Final " + n]]) for n in names}
    missing = [i for i, _ in todo if i not in final]
    unsettled = [i for i, _ in todo if i in final and (
        final[i]["decision"] not in ("Include", "Exclude")
        or (final[i]["decision"] == "Exclude" and final[i]["reason"] not in REASON)
        or (final[i]["decision"] == "Include" and not include_ok(final[i]["kind"], final[i]["family"], final[i])))]
    if missing or unsettled:
        sys.exit(f"Consensus workbook incomplete: {len(missing)} records missing, {len(unsettled)} without a final "
                 "decision, exclusion reason or code.")

    rows_out = []
    for i in ids:
        f = final.get(i) or A[i]
        inc_ = f["decision"] == "Include"
        primary = inc_ and f["kind"] == "Primary study"
        rows_out.append({
            "id": i, "decision": f["decision"].lower(), "reason": REASON.get(f["reason"]) if not inc_ else None,
            "kind": KIND.get(f["kind"]) if inc_ else None, "family": FAMILY.get(f["family"]) if inc_ else None,
            **{c: (YESNO.get(f[c]) if inc_ else None) for c in ("energy", "water", "carbon", "extremes")},
            "validation": VALIDATION.get(f["validation"]) if primary else None,
            "agreed_without_meeting": i not in final})

    inc = [r for r in rows_out if r["decision"] == "include"]
    exc = [r for r in rows_out if r["decision"] == "exclude"]
    summary = {
        "screened": len(rows_out),
        "agreement_inclusion": agree, "kappa_inclusion": round(k, 3),
        "unsure_a": sum(A[i]["decision"] == "Unsure" for i in ids),
        "unsure_b": sum(B[i]["decision"] == "Unsure" for i in ids),
        "settled_by_consensus": len(todo),
        "settled_by_consensus_by_issue": dict(collections.Counter(t for _, t in todo)),
        "excluded": len(exc), "excluded_by_reason": dict(collections.Counter(r["reason"] for r in exc)),
        "included": len(inc), "included_primary": sum(r["kind"] == "primary" for r in inc),
        "included_reviews": sum(r["kind"] == "review" for r in inc),
        "included_by_family": dict(collections.Counter(r["family"] for r in inc)),
    }
    llm_path = PR / "data" / "prisma_screening_decisions.json"
    if llm_path.exists():  # how the earlier automated screen compares with the final human decisions
        llm = {r["id"]: r["decision"] for r in json.loads(llm_path.read_text(encoding="utf-8"))}
        both = [r for r in rows_out if r["id"] in llm]
        summary["automated_screen_agreement"] = sum(llm[r["id"]] == r["decision"] for r in both)
        summary["included_by_authors_not_automated"] = [r["id"] for r in both
                                                         if r["decision"] == "include" and llm[r["id"]] == "exclude"]
        summary["excluded_by_authors_not_automated"] = [r["id"] for r in both
                                                         if r["decision"] == "exclude" and llm[r["id"]] == "include"]
    dec_path = (out or PR / "data") / "prisma_human_decisions.json"
    sum_path = (out or PR / "results") / "prisma_human_screening.json"
    dec_path.write_text(json.dumps(rows_out, ensure_ascii=False, indent=1), encoding="utf-8")
    sum_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", dec_path, "and", sum_path)
    print(json.dumps({k_: v for k_, v in summary.items() if not isinstance(v, list)}, indent=1))
    for k_ in ("included_by_authors_not_automated", "excluded_by_authors_not_automated"):
        if k_ in summary:
            print(k_, len(summary[k_]))


if __name__ == "__main__":
    main()
