"""Fig. B: share of 30-min intervals with a negative price and with price >= 300 AUD/MWh by hour of day, NSW1.
Reads review/data/au_analysis_summary.json written by au_analysis.py (30-min trading-interval basis).
Usage: cd ~ && python fig_s10_midday.py
"""
import sys
import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import paper_style as ps

S = json.load(open(r"c:\My PC\Reviews\2\paper\review\data\au_analysis_summary.json"))
Y = S["analysis2"]["comparable_30min"]["by_year"]
x = np.arange(24) + 0.5

ps.apply()
fig, axes = plt.subplots(1, 2, figsize=(7.04, 2.85))
for ax, key, title, yl in [(axes[0], "neg_share_by_hod", "Negative price", "Share of intervals (%)"),
                           (axes[1], "hi_share_by_hod", "Price of 300 or more", "Share of intervals (%)")]:
    for y in range(2020, 2024):
        ax.plot(x, 100 * np.array(Y[str(y)][key]), color=ps.GRAY, lw=0.7, alpha=0.8)
    ax.plot(x, 100 * np.array(Y["2019"][key]), color=ps.BLUE, lw=1.4)
    ax.plot(x, 100 * np.array(Y["2024"][key]), color=ps.RED, lw=1.4)
    ax.set_xlim(0, 24)
    ax.set_xticks([0, 6, 12, 18, 24])
    ax.set_xlabel("Hour of day (NEM time)")
    ax.set_ylabel(yl)
ps.panel_title(axes[0], 0, "Negative price")
ps.panel_title(axes[1], 1, "Price of 300 AUD/MWh or more")
axes[0].set_ylim(0, None)
axes[1].set_ylim(0, None)
fig.tight_layout(w_pad=1.2)
hs = [Line2D([], [], color=ps.BLUE, lw=1.4, label="2019"),
      Line2D([], [], color=ps.GRAY, lw=0.7, label="2020 to 2023"),
      Line2D([], [], color=ps.RED, lw=1.4, label="2024")]
fig.legend(handles=hs, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=3, frameon=False,
           handlelength=2.0, columnspacing=1.6)
ps.save(fig, r"c:\My PC\Reviews\2\paper\figures\fig_s10_midday")
