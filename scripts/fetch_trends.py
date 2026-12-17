"""Fetch annual OpenAlex record counts for the publication-trend figure (Fig. s1-trends).

Queries search titles and abstracts. Results go to data/openalex_trends.json with the query
strings and the retrieval date, so the figure can be reproduced.
Usage: python scripts/fetch_trends.py
"""
import datetime, json, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DC = '("data center" OR "data centre" OR "data centers" OR "data centres" OR datacenter OR datacenters)'
AI = ('("machine learning" OR "deep learning" OR "reinforcement learning" OR "artificial intelligence"'
      ' OR "neural network" OR "foundation model" OR "large language model")')
QUERIES = {
    "all": f"{DC} AND {AI}",
    "energy": f"{DC} AND {AI} AND energy",
    "water": f"{DC} AND {AI} AND water",
    "carbon": f"{DC} AND {AI} AND (carbon OR emission OR emissions)",
}

def counts(q):
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(
        {"filter": f"title_and_abstract.search:{q},publication_year:2015-2026",
         "group_by": "publication_year"})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-trend-script"})) as r:
        d = json.load(r)
    return {g["key"]: g["count"] for g in d["group_by"]}

out = {"source": "OpenAlex API, title_and_abstract.search",
       "retrieved": datetime.date.today().isoformat(), "queries": QUERIES, "counts": {}}
for k, q in QUERIES.items():
    out["counts"][k] = counts(q)
    print(k, sorted(out["counts"][k].items()))
    time.sleep(2)
(ROOT / "data" / "openalex_trends.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
