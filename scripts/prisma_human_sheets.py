"""Write the two screening workbooks for independent title-and-abstract screening by two authors.

Both workbooks hold the same records in the same order and nothing about any earlier screening decision,
so each reviewer judges every record alone. The criteria sheet repeats review/prisma/protocol/screening_protocol.md
in plain words. The abstracts come from review/prisma/private/abstracts.json. Many abstracts are copyrighted:
keep the workbooks among the authors and out of the public release.

Usage: python scripts/prisma_human_sheets.py [review/prisma/private/abstracts.json] [out_dir]
       (default out_dir: Screening_Two_Authors/ in the paper folder; needs openpyxl, which -I hides when it sits in the user site packages)
"""
import json
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
PR = ROOT / "review" / "prisma"
ABS = Path(sys.argv[1]) if len(sys.argv) > 1 else PR / "private" / "abstracts.json"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "Screening_Two_Authors"

# Labels of the drop-down lists. Excel list validation splits on commas, so no label holds a comma.
DECISIONS = ["Include", "Exclude", "Unsure"]
REASONS = ["Not a study", "Not about data centers", "No energy or water or carbon",
           "No AI method or AI footprint or extreme"]
KINDS = ["Primary study", "Review"]
FAMILIES = ["Generative AI or agents", "Reinforcement learning", "Predictive control or digital twin",
            "Other machine learning", "Footprint of AI (no AI method)", "Climate extremes (no AI method)"]
YESNO = ["Yes", "No"]
VALIDATION = ["Field", "Experiment or simulation", "None"]
NO_ABSTRACT = "[No abstract available. Judge on the title.]"

HEAD = ["No.", "Record ID", "Year", "Document type", "Venue", "Publisher library", "DOI", "Title", "Abstract",
        "Decision", "Exclusion reason", "Study kind", "Method family", "Energy", "Water", "Carbon",
        "Climate extremes", "Validation", "Note"]
WIDTH = [6, 9, 6, 14, 24, 16, 14, 50, 90, 11, 24, 13, 22, 8, 8, 8, 10, 14, 25]

INSTRUCTIONS = [
    ("Screening workbook of reviewer {who}", True),
    ("", False),
    ("Purpose: independent title-and-abstract screening of the systematic search of the review of AI for the "
     "energy, water and carbon of AI data centers under climate extremes.", False),
    ("Records: {n:,} records left after the removal of ineligible document types, non-English records and "
     "duplicates.", False),
    ("", False),
    ("How to screen", True),
    ("1. Work alone. Do not look at the workbook of the other reviewer until both are complete.", False),
    ("2. Read the title and the abstract on the sheet Records. Judge the record against the sheet Criteria.", False),
    ("3. Pick the Decision from the list: Include, Exclude or Unsure.", False),
    ("4. For Exclude, pick the first Exclusion reason that applies (order as on the sheet Criteria).", False),
    ("5. For Include, pick the Study kind and the Method family, and mark Energy, Water, Carbon and Climate extremes "
     "with Yes or No. For a primary study, also pick the Validation.", False),
    ("6. Records without an abstract are judged on the title. Use Unsure when the title is not enough.", False),
    ("7. Unsure records and disagreements go to a consensus meeting of both reviewers.", False),
    ("8. Leave the other columns and the order of the rows unchanged. Save the file under its own name.", False),
    ("", False),
    ("Progress", True),
]

XML_BAD = re.compile("[^\u0009\u000a\u000d -퟿-�\U00010000-\U0010ffff]")


def clean(s):
    """Drop characters that XML 1.0 forbids (control characters, lone surrogates, U+FFFE and U+FFFF)."""
    return XML_BAD.sub("", ILLEGAL_CHARACTERS_RE.sub("", s or ""))


def criteria_rows():
    return [
        ("Include a record when both conditions hold", True),
        ("1. It reports a study: original research, a conference paper, a book chapter, a preprint or a review.", False),
        ("2. It concerns data centers and addresses their energy, water or carbon, with at least one of (a) to (c):", False),
        ("   (a) it applies an AI method: machine learning of any kind (supervised, unsupervised, deep learning, neural "
         "networks, reinforcement learning), foundation models, large language models, generative models or AI agents, "
         "and digital twins, surrogate models or model predictive control that use learned models;", False),
        ("   (b) it measures, estimates or models the energy, water or carbon footprint of AI workloads (training or "
         "inference runs, model lifecycles, AI clusters) or of AI data centers;", False),
        ("   (c) it concerns climate extremes or resource stress: heatwaves, extreme heat or weather, drought, water "
         "stress or water restrictions, grid stress events, or climate change effects on operation.", False),
        ("   Data centers include cloud, colocation, hyperscale, enterprise and edge data centers, HPC facilities, server "
         "rooms and AI clusters, with their cooling, power supply, waste heat and the scheduling or placement of their "
         "workloads when energy, water or carbon is a stated objective or result.", False),
        ("   Classical optimization, metaheuristics (genetic algorithms, particle swarm, ant colony), fuzzy logic and "
         "rule-based control count as AI methods solely when combined with a learned model.", False),
        ("When a record is ambiguous but most likely meets both conditions, include it.", False),
        ("", False),
        ("Exclude a record otherwise, with the first reason that applies", True),
        ("Not a study: editorial, call for papers, proceedings front matter, a bare abstract, a table of contents, a "
         "dataset or software description alone.", False),
        ("Not about data centers: buildings, factories, vehicles, power grids or microgrids without data centers; "
         "mobile, IoT and edge devices, offloading between devices and base stations; wireless or optical networks; "
         "chips, accelerators, memory or efficient neural networks judged per operation or per device; data center "
         "used solely as a data source; carbon or water in another sense (carbon nanotubes, soil carbon, water quality).",
         False),
        ("No energy or water or carbon: about data centers, but performance, latency, reliability, failure prediction, "
         "security, networking, storage or cost alone.", False),
        ("No AI method or AI footprint or extreme: about the energy, water or carbon of data centers, but with none of "
         "(a) to (c). Examples: heuristic or metaheuristic VM consolidation, linear or integer programming, classical "
         "control, CFD of cooling alone, waste-heat reuse or liquid cooling designs, PUE statistics.", False),
        ("", False),
        ("Codes of an included record", True),
        ("Study kind: Review for a review, survey, tutorial, position paper or overview; otherwise Primary study.", False),
        ("Method family: the first that applies of", False),
        ("   Generative AI or agents: foundation models, large language models, generative models (GAN, VAE, "
         "diffusion) or AI agents built on them;", False),
        ("   Reinforcement learning: including deep and multi-agent reinforcement learning;", False),
        ("   Predictive control or digital twin: model predictive control, digital twins or surrogate-based "
         "optimization that use learned models;", False),
        ("   Other machine learning: prediction, forecasting, classification, clustering, anomaly detection, learned "
         "scheduling, and reviews that cover several AI families evenly;", False),
        ("   Footprint of AI (no AI method): the study measures, estimates or models the energy, water or carbon of AI "
         "workloads or AI data centers;", False),
        ("   Climate extremes (no AI method): no AI method and no AI footprint; the study concerns condition (c) alone.",
         False),
        ("Energy, Water, Carbon: Yes when the record addresses that resource as an objective, a constraint or a reported "
         "result. At least one is Yes.", False),
        ("Climate extremes: Yes when the record concerns condition (c), with or without AI.", False),
        ("Validation (primary studies alone): Field for results measured in an operating data center, a production "
         "cluster or a cloud fleet; Experiment or simulation for simulation, emulation, testbed, laboratory, benchmark "
         "or trace-driven results; None for conceptual work without quantitative results.", False),
    ]


def text_sheet(ws, rows, width=150):
    ws.column_dimensions["A"].width = width
    for i, (txt, bold) in enumerate(rows, start=1):
        c = ws.cell(row=i, column=1, value=txt)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if bold:
            c.font = Font(bold=True, size=12)


def build(who, recs):
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    rows = [(t.format(who=who, n=len(recs)), b) for t, b in INSTRUCTIONS]
    text_sheet(ins, rows)
    last = len(recs) + 1
    r = len(rows) + 1
    ins.cell(row=r, column=1, value=f'=COUNTA(Records!J2:J{last})&" of {len(recs):,} records have a decision"')
    ins.cell(row=r + 1, column=1, value=f'=COUNTIF(Records!J2:J{last},"Include")&" included, "&COUNTIF(Records!J2:J'
                                        f'{last},"Exclude")&" excluded, "&COUNTIF(Records!J2:J{last},"Unsure")&" unsure"')

    cri = wb.create_sheet("Criteria")
    text_sheet(cri, criteria_rows())

    ws = wb.create_sheet("Records")
    ws.append(HEAD)
    fill = PatternFill("solid", fgColor="DDE7F2")
    for j, w in enumerate(WIDTH, start=1):
        col = ws.cell(row=1, column=j).column_letter
        ws.column_dimensions[col].width = w
        ws.cell(row=1, column=j).font = Font(bold=True)
        ws.cell(row=1, column=j).fill = fill
    for i, rec in enumerate(recs, start=1):
        ws.append([i, rec["rid"], rec["year"], rec["type"], clean(rec["venue"]), rec["library"], rec["doi"],
                   clean(rec["title"]), clean(rec["abstract"])] + [None] * 10)
        row = i + 1
        if rec["doi"]:
            ws.cell(row=row, column=7).hyperlink = "https://doi.org/" + rec["doi"]
            ws.cell(row=row, column=7).font = Font(color="1F4E99", underline="single")
        for j in (5, 8, 9, 19):
            ws.cell(row=row, column=j).alignment = Alignment(wrap_text=True, vertical="top")
        for j in (1, 2, 3, 4, 6, 7) + tuple(range(10, 19)):
            ws.cell(row=row, column=j).alignment = Alignment(vertical="top")
    for col, items in (("J", DECISIONS), ("K", REASONS), ("L", KINDS), ("M", FAMILIES), ("N", YESNO), ("O", YESNO),
                       ("P", YESNO), ("Q", YESNO), ("R", VALIDATION)):
        dv = DataValidation(type="list", formula1='"' + ",".join(items) + '"', allow_blank=True,
                            showErrorMessage=True, errorTitle="Pick from the list",
                            error="Choose one entry of the drop-down list.")
        ws.add_data_validation(dv)
        dv.add(f"{col}2:{col}{last}")
    ws.freeze_panes = "J2"
    ws.auto_filter.ref = f"A1:S{last}"
    wb.active = wb.index(ws)
    return wb


def main():
    abstracts = json.loads(ABS.read_text(encoding="utf-8"))
    inp = json.loads((PR / "data" / "prisma_screening_input.json").read_text(encoding="utf-8"))["records"]
    recs = []
    for r in inp:
        ab = (abstracts.get(r["id"]) or {}).get("abstract") or ""
        recs.append({"rid": r["id"], "year": r["year"], "type": r["type"], "venue": r.get("venue") or "",
                     "library": r["library"], "doi": clean(r.get("doi") or "").replace("https://doi.org/", ""),
                     "title": r["title"] or "", "abstract": ab.strip() or NO_ABSTRACT})
    OUT.mkdir(parents=True, exist_ok=True)
    for who in ("A", "B"):
        p = OUT / f"Screening_Reviewer_{who}.xlsx"
        if p.exists():
            sys.exit(f"{p} exists already; move it away first so a filled workbook is never overwritten.")
    for who in ("A", "B"):
        p = OUT / f"Screening_Reviewer_{who}.xlsx"
        build(who, recs).save(p)
        print("written", p)
    n_abs = sum(r["abstract"] != NO_ABSTRACT for r in recs)
    print(f"{len(recs)} records, {n_abs} with an abstract, {len(recs) - n_abs} title alone")


if __name__ == "__main__":
    main()
