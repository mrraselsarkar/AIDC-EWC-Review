"""NSW stress day 16 Dec 2024 against other December 2024 weekdays (AEMO data).
Usage: python fig_s10_stressday.py <path to PRICE_AND_DEMAND_202412_NSW1.csv>
"""
import sys
import csv
import datetime as dt
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import paper_style as ps

path = sys.argv[1]
rows = []
with open(path, newline="") as f:
    for r in csv.DictReader(f):
        # SETTLEMENTDATE is the interval end; shift to interval start (NEM time, AEST)
        t = dt.datetime.strptime(r["SETTLEMENTDATE"], "%Y/%m/%d %H:%M:%S") - dt.timedelta(minutes=5)
        rows.append((t, float(r["TOTALDEMAND"]), float(r["RRP"])))
T = [r[0] for r in rows]
D = np.array([r[1] for r in rows])
P = np.array([r[2] for r in rows])
days = sorted({t.date() for t in T})
STRESS = dt.date(2024, 12, 16)
idx = {d: [i for i, t in enumerate(T) if t.date() == d] for d in days}
hours = lambda d: np.array([(T[i].hour * 60 + T[i].minute) / 60 for i in idx[d]])
wk = [d for d in days if d.weekday() < 5 and d != STRESS and len(idx[d]) == 288]
x = hours(STRESS)
Dm = np.array([D[idx[d]] for d in wk])
Pm = np.array([P[idx[d]] for d in wk])
Ds, Ps_ = D[idx[STRESS]], P[idx[STRESS]]

# facts
i = int(np.argmax(Ds)); j = int(np.argmax(Ps_))
print("Pm min",Pm.min(),"Ds min",Ps_.min(),"min at",T[idx[STRESS][int(np.argmin(Ps_))]].time());print("n intervals", len(rows), "other weekdays", len(wk), "min RRP all month", P.min(),
      "negative intervals", int((P < 0).sum()), "on stress day", int((Ps_ < 0).sum()))
print("peak demand", Ds[i], T[idx[STRESS][i]].time(), "(interval start)")
print("max RRP", Ps_[j], T[idx[STRESS][j]].time(), "(interval start)")
dm_stress = Ps_.mean(); dm_other = np.median([P[idx[d]].mean() for d in wk])
print("daily mean RRP stress", dm_stress, "median other", dm_other)
mx = {d: D[idx[d]].max() for d in days}
top = max(mx, key=mx.get)
print("highest daily peak in Dec", top, mx[top], "stress peak rank",
      sorted(mx.values(), reverse=True).index(mx[STRESS]) + 1)
print("other-weekday max demand", Dm.max(), "median peak", np.median(Dm.max(axis=1)))
print("max RRP other weekdays", Pm.max(), "price cap-level intervals stress day", int((Ps_ >= 15000).sum()))
print("stress-day hours with RRP>300:", [str(T[idx[STRESS][k]].time()) for k in range(288) if Ps_[k] > 300])

ps.apply()
fig, axes = plt.subplots(1, 2, figsize=(7.06, 2.85))
a, b = axes
a.fill_between(x, Dm.min(0), Dm.max(0), color="#d9d9d9", lw=0, label="Other weekdays: range")
a.plot(x, np.median(Dm, 0), color=ps.BLUE, lw=1.3, label="Other weekdays: median")
a.plot(x, Ds, color=ps.RED, lw=1.3, label="16 December 2024")
a.set_ylabel("Demand (MW)")
ps.panel_title(a, 0, "Demand")

b.fill_between(x, Pm.min(0), Pm.max(0), color="#d9d9d9", lw=0)
b.plot(x, np.median(Pm, 0), color=ps.BLUE, lw=1.3)
b.plot(x, Ps_, color=ps.RED, lw=1.3)
b.set_yscale("symlog", linthresh=100, linscale=1.0)
b.set_ylim(min(-100, Pm.min(), Ps_.min()), 20000)
b.set_yticks([-1000, -100, 0, 100, 1000, 10000])
b.set_yticklabels(["-1,000", "-100", "0", "100", "1,000", "10,000"])
b.set_ylabel("Price (AUD/MWh)")
ps.panel_title(b, 1, "Price")
for ax in axes:
    ax.set_xlim(0, 24)
    ax.set_xticks([0, 6, 12, 18, 24])
    ax.set_xlabel("Time of day (h)")
a.set_ylim(3000, 14000)
a.set_yticks(np.arange(4000, 15000, 2000))
a.set_yticklabels([f"{v:,}" for v in np.arange(4000, 15000, 2000)])
fig.tight_layout(w_pad=1.2)
h, l = a.get_legend_handles_labels()
order = [2, 1, 0]
fig.legend([h[k] for k in order], [l[k] for k in order], loc="upper center",
           bbox_to_anchor=(0.5, 0.02), ncol=3, frameon=False, handlelength=2.0, columnspacing=1.6)
ps.save(fig, r"c:\My PC\Reviews\2\paper\figures\fig_s10_stressday")
