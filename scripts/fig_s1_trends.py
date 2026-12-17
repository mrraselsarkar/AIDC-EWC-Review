"""Publication trend of AI for data-center energy, water and carbon (OpenAlex counts).

Reads data/openalex_trends.json (written by fetch_trends.py) and draws
figures/fig_s1_trends.pdf/png. Usage: python scripts/fig_s1_trends.py
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.pyplot as plt
import paper_style as ps

ROOT = Path(__file__).resolve().parent.parent
d = json.loads((ROOT / "data" / "openalex_trends.json").read_text(encoding="utf-8"))["counts"]
years = list(range(2018, 2027))
c = {k: [d[k].get(str(y), 0) for y in years] for k in d}
series = [("Energy", "energy", ps.BLUE, "o"), ("Carbon or emissions", "carbon", ps.EXTRA[0], "s"),
          ("Water", "water", ps.EXTRA[1], "^")]

ps.apply()
fig, axes = plt.subplots(1, 2, figsize=(7.96, 2.80))
ps.panel_title(axes[0], 0, "Records per year")
ps.panel_title(axes[1], 1, "Share of all records")
axes[0].semilogy(years, c["all"], color=ps.GRAY, lw=1.6, ls=(0, (4, 2.5)), label="All records")
for lab, k, col, mk in series:
    axes[0].semilogy(years, c[k], color=col, lw=1.2, marker=mk, ms=3.5, label=lab)
    axes[1].plot(years, [100 * a / b for a, b in zip(c[k], c["all"])], color=col, lw=1.2,
                 marker=mk, ms=3.5, label=lab)
axes[0].set_ylabel("Records")
ps.plain_log_ticks(axes[0])
axes[1].set_ylabel("Share (%)")
axes[1].set_ylim(0, 50)
for a in axes:
    a.set_xlabel("Publication year")
    a.set_xticks(years[::2])
    a.grid(True, which="major", axis="y")
ps.bottom_legend(fig, axes, ncol=4)
fig.subplots_adjust(wspace=0.36)
ps.save(fig, ROOT / "figures" / "fig_s1_trends")
for lab, k, *_ in series:
    print(lab, [f"{y}:{100*a/b:.1f}%" for y, a, b in zip(years, c[k], c["all"])])
