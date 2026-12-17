"""Illustrative break-even model for Section 9 (parameters in Table tab:s9-assumptions)."""
import sys
sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import numpy as np, matplotlib.pyplot as plt
import paper_style as ps

H = 8760.0            # h per year
PUE = 1.3
OVH_FRAC = PUE - 1.0  # non-IT overhead as a share of IT energy
COOL_SHARE = 0.15 / 0.40   # cooling share of the non-IT overhead (Evans and Gao: 40 % cooling = 15 % overhead)
SAVE = 0.09           # cooling-energy saving fraction (Lazic et al.)
LIFE = 5.0            # years, amortization of one-off training
EF_G = 0.64           # tCO2e/MWh, NSW scope 2 (2025-26)
EF_W = 1.25           # m3/MWh, black-coal water consumption proxy
TPU_KW = 0.4          # assumed kW per accelerator including host share

# AI stacks: (recurring MWh/yr, one-off MWh)
cpu = 0.20 * H / 1000 * PUE                       # 0.2 kW server, always on
rl_train = 168 * 0.4 / 1000 * PUE                 # one GPU-week at 0.4 kW
llm_calls = 288 * 3 * 1.0e-6 * 365 * PUE                # 864 calls/day at 1 Wh -> MWh/yr
llm_train = 20000 * 1.0e-6 * PUE                        # 20,000 validation calls
ens = 50 * 8 / 60 * TPU_KW / 1000 * PUE * 365     # 50 members x 8 min, daily
ft = 1.5 * 24 * 32 * TPU_KW / 1000 * PUE * 12     # monthly fine-tuning, 1.5 d on 32 devices
pre = (3.5 + 1.5) * 24 * 32 * TPU_KW / 1000 * PUE # initial training of a regional model
# Cumulative stacks: the LLM agent supervises the controller (Section 7 hierarchy), and the
# full stack adds a daily generative ensemble and monthly fine-tuning on top of both.
stacks = {
    "Controller": (cpu, rl_train, ps.BLUE),
    "Controller + LLM agent": (cpu + llm_calls, rl_train + llm_train, ps.EXTRA[0]),
    "Full stack": (cpu + llm_calls + ens + ft, rl_train + llm_train + pre, ps.RED),
}

def saving(P, s=SAVE):
    return s * COOL_SHARE * OVH_FRAC * P * H     # MWh/yr

if __name__ == "__main__":
    P = np.logspace(-1, 2, 200)
    ps.apply()
    fig, axes = plt.subplots(1, 2, figsize=(7.90, 2.85))
    ps.panel_title(axes[0], 0, "Annual energy")
    ps.panel_title(axes[1], 1, "Payback time")
    h_save, = axes[0].loglog(P, saving(P), color="black", lw=1.3, label="Operational saving")
    h_stack = []
    # The controller and the controller + LLM agent lie close together, so the second is drawn
    # dashed with open markers on top of the solid blue controller line.
    style = {"Controller": dict(ls="-", marker=None),
             "Controller + LLM agent": dict(ls=(0, (4, 2)), marker="o", markevery=0.12, ms=3.2,
                                            mfc="white", mew=0.9),
             "Full stack": dict(ls="-", marker=None)}
    for k, (rec, one, col) in reversed(list(stacks.items())):     # full stack (red) first
        tot = rec + one / LIFE
        h, = axes[0].loglog(P, np.full_like(P, tot), color=col, lw=1.3, label=k, **style[k])
        h_stack.append(h)
        net = saving(P) - rec
        tau = np.where(net > 0, one / np.where(net > 0, net, 1) * 365.0, np.nan)
        axes[1].loglog(P, tau, color=col, lw=1.3, label=k, **style[k])
    h_life = axes[1].axhline(LIFE * 365, color=ps.GRAY, lw=1.6, ls=(0, (4, 2.5)),
                             label="Amortization lifetime")
    axes[0].set_xlabel("IT load (MW)"); axes[1].set_xlabel("IT load (MW)")
    axes[0].set_ylabel("Energy (MWh/yr)"); axes[1].set_ylabel("Payback time (days)")
    axes[0].set_ylim(1, 1e4); axes[1].set_ylim(1e-3, 1e5)
    for a in axes: ps.plain_log_ticks(a, "both")      # plain numbers, no smaller exponents
    for a in axes: a.grid(True, which="major", axis="y")
    # one legend below: reference line first, then the saving, then the stacks
    hs = [h_life, h_save] + h_stack
    fig.legend(hs, [h.get_label() for h in hs], loc="upper center", bbox_to_anchor=(0.5, -0.02),
               ncol=3, frameon=False, handlelength=2.2, columnspacing=1.6)
    fig.subplots_adjust(wspace=0.32)
    ps.save(fig, r"c:\My PC\Reviews\2\paper\figures\fig_s9_breakeven")
    # printed numbers for the text
    print(f"cpu {cpu:.3f} rl_train {rl_train:.3f} llm {llm_calls:.3f} ens {ens:.3f} ft {ft:.3f} pre {pre:.3f}")
    for Pm in (0.1, 1, 10, 100):
        s = saving(Pm)
        row = [f"P={Pm}: save {s:.1f} MWh/yr = {s*EF_G:.1f} tCO2e = {s*EF_W:.0f} m3"]
        for k, (rec, one, col) in stacks.items():
            net = s - rec
            row.append(f"{k[:8]} ovh {rec:.2f} ratio {(rec+one/LIFE)/s:.3f} tau {one/net*365 if net>0 else float('inf'):.1f} d")
        print(" | ".join(row))
    for Pm in (0.1,0.2,0.5,1):
        print(Pm, "40% case save", saving(Pm,0.40))
    x = [(rec+one/LIFE) for rec,one,_ in stacks.values()][2]
    print("break-even IT load, stack iii (MW):", x/ (SAVE*COOL_SHARE*OVH_FRAC*H), " at 40%:", x/(0.40*COOL_SHARE*OVH_FRAC*H))
    print("stack iii carbon overhead tCO2e/yr", x*EF_G, "water", x*EF_W)
