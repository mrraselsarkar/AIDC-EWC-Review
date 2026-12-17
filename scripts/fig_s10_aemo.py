"""NEM data-centre electricity from the AEMO 2026 ESOO data-centre forecasting overview (Section 10).

Published values (text of the overview): about 5 TWh in FY2026 (about 3 % of NEM operational
consumption, 165 data centres), Step Change about 15 TWh by FY2030 and 34 TWh by FY2036, high
data-centre growth sensitivity about 52 TWh by FY2036; FY2026 regional split NSW 66 %, VIC 30 %,
SA 2 %, QLD 1 %, TAS below 1 %.
The annual series are not published as numbers. They were read from the vector chart of the
overview (marker coordinates converted with its gridlines, accuracy about 0.1-0.2 TWh); the
read values reproduce the published anchors (5.0, 15.3, 33.7).
"""
import sys
sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import matplotlib.pyplot as plt
import paper_style as ps

actual = {2020: 1.9, 2021: 2.2, 2022: 2.7, 2023: 2.9, 2024: 3.1, 2025: 3.8}
blended = dict(zip(range(2026, 2037), [5.0, 7.6, 9.8, 12.6, 15.3, 18.8, 22.7, 26.2, 29.1, 31.6, 33.7]))
project = dict(zip(range(2027, 2037), [8.4, 12.1, 16.0, 20.2, 25.7, 32.3, 37.5, 42.0, 45.9, 48.8]))
economic = dict(zip(range(2028, 2037), [8.1, 9.3, 10.5, 11.8, 13.2, 14.7, 16.0, 17.2, 18.4]))
published = {2026: 5, 2030: 15, 2036: 34}
high_growth = {2036: 52}
regions = {"NSW": 66, "VIC": 30, "SA": 2, "QLD": 1, "TAS": 0.5}   # TAS is below 1 %, drawn at 0.5

if __name__ == "__main__":
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(8.18, 2.90), gridspec_kw={"width_ratios": [1.55, 1]})
    ax = axes[0]
    ps.panel_title(ax, 0, "NEM data-center use")
    ps.panel_title(axes[1], 1, "Regions in FY2026")
    # connect the last recorded year to the forecast start so the series reads as one line
    h_act, = ax.plot(list(actual) + [2026], list(actual.values()) + [blended[2026]], color="black", lw=1.3,
                     label="Historical estimate")
    h_bl, = ax.plot(list(blended), list(blended.values()), color=ps.BLUE, lw=1.3, label="Step Change, blended")
    h_pr, = ax.plot(list(project), list(project.values()), color=ps.LIGHT_BLUE, lw=1.2, ls=(0, (4, 2)),
                    label="Project-based")
    h_ec, = ax.plot(list(economic), list(economic.values()), color=ps.GRAY, lw=1.2, ls=(0, (1.2, 1.6)),
                    label="Economic-based")
    h_pub, = ax.plot(list(published), list(published.values()), ls="none", marker="o", ms=4.5,
                     mfc="white", mec="black", mew=1.0, label="Published value")
    h_hi, = ax.plot(list(high_growth), list(high_growth.values()), ls="none", marker="^", ms=5,
                    mfc="white", mec=ps.GRAY, mew=1.0, label="High-growth sensitivity")
    ax.set_xlim(2019.5, 2036.5)
    ax.set_xticks(range(2020, 2037, 4))
    ax.set_xticklabels([f"FY{y % 100:02d}" for y in range(2020, 2037, 4)])
    ax.set_ylim(0, 56)
    ax.set_ylabel("Consumption (TWh)")
    ax.grid(True, axis="y")
    b = axes[1]
    xs = range(len(regions))
    b.bar(xs, list(regions.values()), width=0.62, color=ps.BLUE, edgecolor=ps.shade(ps.BLUE), lw=0,
          hatch=ps.HATCHES[2])
    b.set_xticks(list(xs))
    b.set_xticklabels(list(regions))
    b.set_ylim(0, 75)
    b.set_ylabel("Share of data-center use (%)")
    b.grid(True, axis="y")
    b.set_axisbelow(True)
    hs = [h_pub, h_act, h_bl, h_pr, h_ec, h_hi]
    fig.legend(hs, [h.get_label() for h in hs], loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3,
               frameon=False, handlelength=2.2, columnspacing=1.4)
    fig.subplots_adjust(wspace=0.38)
    ps.save(fig, r"c:\My PC\Reviews\2\paper\figures\fig_s10_aemo")
    print("growth FY26 to FY36:", blended[2036] / blended[2026])
