"""Fig. A: coincidence of heat, high demand and price stress in NSW summers (2019-20 to 2024-25).
Reads review/data/au_analysis_summary.json written by au_analysis.py.
Usage: cd ~ && python fig_s10_coincidence.py
"""
import sys
import json
import numpy as np
import matplotlib.pyplot as plt

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import paper_style as ps

S = json.load(open(r"c:\My PC\Reviews\2\paper\review\data\au_analysis_summary.json"))
A = S["analysis1"]; M = A["main_dry_q95"]
keys = ["heat_demand", "heat_price", "demand_price", "triple"]
cats = ["Heat & demand", "Heat & price", "Demand & price", "All three"]
obs = [M[k]["obs_per1000"] for k in keys]
exp = [M[k]["exp_per1000"] for k in keys]

ps.apply()
fig, axes = plt.subplots(1, 2, figsize=(7.01, 2.85))
a, b = axes
ps.grouped_bars(a, cats, {"Observed": obs, "Expected under independence": exp})
a.set_yscale("log")
a.set_ylim(0.005, 50)
ps.plain_log_ticks(a)
a.set_ylabel("Hours per 1,000 summer hours")
ps.panel_title(a, 0, "Joint frequency")

x = np.arange(24)
ob = np.array(A["triple_hour_of_day_counts"], float)
ex = np.array(A["triple_expected_by_hod_stratified"], float)
w = 0.4
b.bar(x - w / 2, np.where(ob > 0, ob, np.nan), w, color=ps.RED, hatch=ps.HATCHES[0], hatchcolor=ps.shade(ps.RED), linewidth=0)
b.bar(x + w / 2, np.where(ex > 0, ex, np.nan), w, color=ps.BLUE, hatch=ps.HATCHES[1], hatchcolor=ps.shade(ps.BLUE), linewidth=0)
b.set_yscale("log")
b.set_ylim(0.005, 50)
ps.plain_log_ticks(b)
b.set_xlim(11.5, 21.5)
b.set_xticks(np.arange(12, 22, 2))
b.set_xlabel("Hour of day (NEM time)")
b.set_ylabel("Triple-coincident hours")
ps.panel_title(b, 1, "Timing of all three")
fig.tight_layout(w_pad=1.2)
h, l = a.get_legend_handles_labels()
from matplotlib.patches import Patch
hs = [Patch(facecolor=ps.RED, hatch=ps.HATCHES[0], edgecolor=ps.shade(ps.RED), linewidth=0, label="Observed"),
      Patch(facecolor=ps.BLUE, hatch=ps.HATCHES[1], edgecolor=ps.shade(ps.BLUE), linewidth=0, label="Expected under independence")]
fig.legend(handles=hs, loc="upper center", bbox_to_anchor=(0.5, 0.045), ncol=2, frameon=False,
           handlelength=1.8, columnspacing=2.0)
ps.save(fig, r"c:\My PC\Reviews\2\paper\figures\fig_s10_coincidence")
