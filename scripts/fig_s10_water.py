"""Greater Sydney total dam storage 2016-2022 against restriction triggers.
No daily series could be downloaded, so the line joins documented points
(review/data/water/documented_storage_points.csv, official sources and one news source).
Usage: python fig_s10_water.py
"""
import sys
import csv
import json
import datetime as dt
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import paper_style as ps

BASE = r"c:\My PC\Reviews\2\paper"
D = lambda s: dt.date.fromisoformat(s)

pts = []
with open(BASE + r"\review\data\water\documented_storage_points.csv", newline="", encoding="utf8") as f:
    for r in csv.DictReader(f):
        pts.append((D(r["date"]), float(r["storage_pct"])))
pts.sort()
x = [p[0] for p in pts]
y = [p[1] for p in pts]
num = np.array([mdates.date2num(d) for d in x])

# events (BoM National Water Account 2019/2020, Gazette 2020-349, 2017 Metropolitan Water Plan)
L1_START, L2_START, L1_BACK, WWG = D("2019-06-01"), D("2019-12-10"), D("2020-03-01"), D("2020-12-02")
DESAL_FULL = (D("2019-12-01"), D("2020-02-29"))   # "December 2019-February 2020" (month precision)
TRIG = [(60, "Desalination on, 60%"), (50, "Level 1 trigger, 50%"), (40, "Level 2 trigger, 40%")]

# ---- numbers
def at(d):
    return float(np.interp(mdates.date2num(d), num, y))

def crossing(level, d0, d1):
    """first date after d0 at which the piecewise-linear series falls to level (inferred)"""
    t = np.linspace(mdates.date2num(d0), mdates.date2num(d1), 20000)
    v = np.interp(t, num, y)
    k = np.argmax(v <= level)
    return mdates.num2date(t[k]).date() if v[k] <= level else None

months = lambda a, b: (b - a).days / 30.4375
pp_per_month = lambda a, b: (at(a) - at(b)) / months(a, b)
d60 = D("2019-01-15")
d50 = crossing(50, D("2019-01-01"), D("2020-02-08"))
summ = {
    "series_type": "documented points joined by straight lines (no daily series obtained)",
    "n_points": len(pts),
    "storage_30jun2018": at(D("2018-06-30")), "storage_30jun2019": at(D("2019-06-30")),
    "storage_at_level1_start_28may2019": at(D("2019-05-28")),
    "storage_at_level2_announce_22nov2019": at(D("2019-11-22")),
    "min_storage_pct_feb2020": min(y),
    "decline_pp_per_month_jun2018_to_jun2019": pp_per_month(D("2018-06-30"), D("2019-06-30")),
    "decline_pp_per_month_jan2019_to_28may2019": pp_per_month(d60, D("2019-05-28")),
    "decline_pp_per_month_level1_to_22nov2019": pp_per_month(D("2019-05-28"), D("2019-11-22")),
    "decline_pp_per_month_jun2019_to_8feb2020": pp_per_month(D("2019-06-30"), D("2020-02-08")),
    "date_60pct_documented_within": "January 2019 (mid-month assumed)",
    "date_50pct_interpolated": str(d50),
    "date_40pct": "never reached; minimum 43% in early February 2020",
    "months_60pct_to_level1_start": months(d60, L1_START),
    "months_60pct_to_level2_start": months(d60, L2_START),
    "months_50pct_to_level2_start_interp": months(d50, L2_START),
    "months_level1_start_before_50pct_interp": months(L1_START, d50),
    "months_level1_to_level2": months(L1_START, L2_START),
    "storage_pp_above_40pct_trigger_at_level2_22nov": at(D("2019-11-22")) - 40,
    "months_level2_early_vs_40pct_at_jun2019_to_nov2019_rate": (at(D("2019-11-22")) - 40) /
        pp_per_month(D("2019-06-30"), D("2019-11-22")),
    "months_level2_to_easing": months(L2_START, L1_BACK),
    "months_level1_total_jun2019_to_dec2020": months(L1_START, WWG),
    "months_desal_full_period": months(*DESAL_FULL),
}
summ["date_40pct_extrapolated_at_jun2019_to_nov2019_rate_note"] = "inferred only"
with open(BASE + r"\review\data\water_summary.json", "w", encoding="utf8") as f:
    json.dump(summ, f, indent=2, default=str)
for k, v in summ.items():
    print(k, v)

# ---- figure
ps.apply()
fig, ax = plt.subplots(figsize=(7.04, 2.00))
ax.axvspan(L1_START, L2_START, color="#f6c6c6", lw=0, zorder=0)
ax.axvspan(L2_START, L1_BACK, color="#e57373", lw=0, zorder=0)
ax.axvspan(L1_BACK, WWG, color="#f6c6c6", lw=0, zorder=0)
ax.axvspan(*DESAL_FULL, ymin=0.90, ymax=1.0, facecolor="#ffffff", edgecolor="black", hatch="////", lw=0.5, zorder=1)
for lvl, _ in TRIG:
    ax.axhline(lvl, color=ps.GRAY, ls="--", lw=1.0, zorder=2)
ax.plot(x, y, color=ps.BLUE, lw=1.0, ls=":", zorder=3)              # interpolation between points
ax.plot(x, y, color=ps.BLUE, lw=0, marker="o", ms=4, zorder=4)        # documented storage values
ax.set_xlim(D("2016-01-01"), D("2022-07-31"))
ax.set_ylim(30, 100)
ax.set_yticks([30, 40, 50, 60, 70, 80, 90, 100])
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_ylabel("Total storage (%)")
ax.set_xlabel("Year")

handles = [Line2D([], [], color=ps.BLUE, lw=1.0, ls=":", marker="o", ms=4, label="Documented storage")]
handles += [Line2D([], [], color=ps.GRAY, ls="--", lw=1.0, label=lab) for _, lab in TRIG]
handles += [Patch(facecolor="#f6c6c6", label="Level 1 restrictions"),
            Patch(facecolor="#e57373", label="Level 2 restrictions"),
            Patch(facecolor="white", edgecolor="black", hatch="////", lw=0.5, label="Desalination at full output")]
fig.tight_layout()
fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.06), ncol=3, frameon=False,
           handlelength=1.8, columnspacing=1.0)
ps.save(fig, BASE + r"\figures\fig_s10_water")
