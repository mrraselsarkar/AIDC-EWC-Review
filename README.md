# AIDC-EWC-Review

Code and data for the review *AI for energy-water-carbon co-optimization of AI data centers under climate
extremes: A critical review with lessons from Australia* (submitted to Renewable and Sustainable Energy
Reviews). Package built on 2026-12-17.

## Contents

| Path | What it holds |
|---|---|
| `review/prisma/exports/` | Search results per source (OpenAlex and Semantic Scholar for strings 1 and 2, arXiv for string 1), abstracts removed |
| `review/prisma/search_log.md` | Every query exactly as sent, with date and hit count |
| `review/prisma/data/index_metadata.json` | Host organization, document type, language and retraction flag of each record, from OpenAlex |
| `review/prisma/data/prisma_screening_input.json` | The records after removals and deduplication (ids P0001 to P3684), the removed records and the reasons |
| `review/prisma/protocol/screening_protocol.md` | The written screening protocol |
| `review/prisma/screen_out/` | Screening decisions and map codes, one JSON line per record (batch parts `b??_p??`, blind second pass `v_p??`) |
| `review/prisma/data/prisma_parts_plan.json` | Random order of the records, batches and the validation sample |
| `review/prisma/data/prisma_screening_decisions.json` | Every screened record with its decision, reason and codes |
| `review/prisma/results/prisma_summary.json` | Every count of the flow diagram, the map table and the text |
| `review/data/` | Public inputs of the Australian analysis (AEMO price and demand for NSW, ERA5 via Open-Meteo, water storage points) and the derived summaries |
| `scripts/` | Search, preparation, screening support, counting, figure and table scripts, and the Australian analysis |
| `supplement/` | Supplementary material: the PRISMA 2020 checklist (Table S1) |

## Reproduce

Python 3.12 with `numpy`, `pandas`, `matplotlib`, `openpyxl` and `pymupdf`. From this folder:

```
python -I scripts/fetch_arxiv_search.py      # arXiv, string 1
python -I scripts/fetch_open_search.py       # OpenAlex and Semantic Scholar, strings 1 and 2
python -I scripts/prisma_prepare.py          # index lookups, publisher library, removals, deduplication
python -I scripts/prisma_abstracts.py        # fill missing abstracts (Semantic Scholar, Crossref)
python -I scripts/prisma_parts.py            # random batches of 50 records and the validation sample
python -I scripts/prisma_check_part.py all   # check every decision file against the protocol keys
python -I scripts/prisma_analyse.py          # counts -> results/prisma_summary.json
python -I scripts/prisma_figure.py           # PRISMA 2020 flow diagram (TikZ)
python -I scripts/prisma_table.py            # systematic map table
python scripts/au_analysis.py                # Australian compound-stress analysis
```

`prisma_analyse.py` also counts the works cited in the review, which needs the manuscript's bibliography
(`references.bib` and `build/main/main.bbl`, not included). Databases change daily, so a rerun returns somewhat
different counts; the files here are the search of 9 December 2026. Automated queries send a generic User-Agent
and no e-mail address.

## Screening

A large language model (Claude, Anthropic) screened every record against the protocol, in ten random batches,
and coded each included record. A blind second pass covered a random sample of 300 records. The decisions are in
`review/prisma/screen_out/`. Two authors screen the same records independently with
`scripts/prisma_human_sheets.py` and `scripts/prisma_human_merge.py`; once their consensus is complete,
`data/prisma_human_decisions.json` and `results/prisma_human_screening.json` are added to this package. The
workbooks themselves hold the abstracts and stay with the authors.

## Documents not redistributed

NSW water documents used in Section 10 (Metropolitan Water Plan 2017, drought response plans, NSW Government
Gazette 2020 No 349) and the Bureau of Meteorology National Water Account pages are available from the
issuing agencies; the manuscript's reference list gives their addresses.

## Licences

Code: MIT (see `LICENSE`). Derived data, decisions and search metadata: CC BY 4.0. OpenAlex metadata is CC0;
Semantic Scholar metadata follows the Semantic Scholar API licence; arXiv metadata is CC0; AEMO data are used under
AEMO's copyright permissions; ERA5 data are from the Copernicus Climate Change Service via Open-Meteo (CC BY 4.0).
