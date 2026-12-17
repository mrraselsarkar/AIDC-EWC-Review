"""Quantitative Australian analysis for Section 10 (NSW1, AEMO + ERA5 via Open-Meteo).
Writes review/data/au_analysis_summary.json. Run: cd ~ && python <this file>
"""
import sys
import json
import numpy as np

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import au_common as ac

OUT = r"c:\My PC\Reviews\2\paper\review\data\au_analysis_summary.json"
NB, SEED = 1000, 20260101
rng = np.random.default_rng(SEED)
S = {"meta": {"bootstrap_draws": NB, "seed": SEED, "tz": "NEM time (AEST, UTC+10)"}}

start, dur, dem, rrp, files = ac.load_aemo()
S["meta"]["aemo_files"] = len(files)
S["meta"]["aemo_intervals"] = int(len(start))
S["meta"]["aemo_intervals_30min"] = int((dur == 30).sum())
S["meta"]["aemo_intervals_5min"] = int((dur == 5).sum())
S["meta"]["aemo_first_start"] = str(start[0]); S["meta"]["aemo_last_end"] = str(start[-1] + dur[-1].astype("timedelta64[m]"))
S["meta"]["first_5min_interval_start"] = str(start[dur == 5][0])

# ------------------------------------------------------------------ Analysis 1
hr, price_h, dem_h, cov = ac.hourly(start, dur, dem, rrp)
assert (cov == 60).all()
month = (hr.astype("datetime64[M]").astype(int) % 12) + 1
year = hr.astype("datetime64[Y]").astype(int) + 1970
summer_year = np.where(month == 12, year, year - 1)       # summer labelled by its December year
is_sum = np.isin(month, [12, 1, 2]) & (summer_year >= 2019) & (summer_year <= 2024)
# summer hours must lie within data (Dec 2019 .. Feb 2025)
sh = hr[is_sum]
S["meta"]["summer_hours"] = int(is_sum.sum())
S["meta"]["summer_days"] = int(len(np.unique(sh.astype("datetime64[D]"))))
sy = summer_year[is_sum]
hod = (sh - sh.astype("datetime64[D]").astype("datetime64[h]")).astype(int)
day_all = sh.astype("datetime64[D]")
ud, day_idx = np.unique(day_all, return_inverse=True)
nd = len(ud)
P = price_h[is_sum]; D = dem_h[is_sum]


def weather(site):
    t, T, RH, Td, Tw, j = ac.load_weather(site)
    lookup = {k: i for i, k in enumerate(t)}
    ix = np.array([lookup[k] for k in sh])
    return T[ix], Tw[ix], RH[ix], j


def boot_idx():
    """Day-block bootstrap: indices of days drawn with replacement."""
    return rng.integers(0, nd, size=(NB, nd))


BI = boot_idx()      # same draws for every configuration


def day_sums(ev_stack):
    """ev_stack: (k, nhours) 0/1 -> (k, nd) per-day counts."""
    out = np.zeros((ev_stack.shape[0], nd))
    for i in range(ev_stack.shape[0]):
        out[i] = np.bincount(day_idx, weights=ev_stack[i], minlength=nd)
    return out


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def coincidence(Hev, Dev, Pev, label_h="heat"):
    n = len(Hev)
    ev = np.vstack([Hev, Dev, Pev, Hev & Dev, Hev & Pev, Dev & Pev, Hev & Dev & Pev]).astype(float)
    tot = ev.sum(1)
    ds = day_sums(ev)
    bt = ds[:, BI].sum(2)                  # (7, NB)
    nb = nd * 0 + np.bincount(day_idx, minlength=nd)[BI].sum(1)   # hours in each draw
    pH, pD, pP = tot[0] / n, tot[1] / n, tot[2] / n
    res = {"n_hours": int(n), "n_heat": int(tot[0]), "n_demand": int(tot[1]), "n_price": int(tot[2]),
           "freq_heat": pH, "freq_demand": pD, "freq_price": pP}
    bH, bD, bP = bt[0] / nb, bt[1] / nb, bt[2] / nb
    names = ["heat_demand", "heat_price", "demand_price", "triple"]
    obs = tot[3:]
    exp = [pH * pD, pH * pP, pD * pP, pH * pD * pP]
    bexp = [bH * bD, bH * bP, bD * bP, bH * bD * bP]
    for k, nm in enumerate(names):
        o = obs[k] / n
        with np.errstate(divide="ignore", invalid="ignore"):
            br = (bt[3 + k] / nb) / bexp[k]
        br = br[np.isfinite(br)]
        res[nm] = {"n_obs": int(obs[k]), "obs_per1000": 1000 * o, "exp_per1000": 1000 * exp[k],
                   "exp_count": exp[k] * n, "ratio": o / exp[k] if exp[k] > 0 else None,
                   "ratio_ci95": ci(br) if len(br) else None, "ratio_boot_finite": int(len(br)),
                   "obs_per1000_ci95": ci(1000 * bt[3 + k] / nb),
                   "exp_per1000_ci95": ci(1000 * np.array(bexp[k]))}
    cp = tot[4] / tot[0] if tot[0] else None
    with np.errstate(divide="ignore", invalid="ignore"):
        bcp = bt[4] / bt[0]
        bcp2 = np.where(bt[0] > 0, bcp, np.nan)
        # P(price | not heat)
        bnp = (bt[2] - bt[4]) / (nb - bt[0])
    res["p_price_given_heat"] = {"value": cp, "ci95": ci(bcp2[np.isfinite(bcp2)]), "p_price": pP,
                                 "p_price_ci95": ci(bP), "ratio_to_marginal": cp / pP if pP else None,
                                 "ratio_ci95": ci((bcp2 / bP)[np.isfinite(bcp2)]),
                                 "p_price_given_not_heat": (tot[2] - tot[4]) / (n - tot[0])}
    res["p_price_given_demand"] = {"value": tot[5] / tot[1] if tot[1] else None}
    res["p_price_given_heat_and_demand"] = {"value": tot[6] / tot[3] if tot[3] else None, "n_cond": int(tot[3])}
    return res, ev


def thr(x, q):
    return np.percentile(x, q)


T_m, Tw_m, RH_m, jm = weather("main")
T_c, Tw_c, RH_c, jc = weather("cbd")
S["meta"]["weather_main"] = {"lat": jm["latitude"], "lon": jm["longitude"], "elevation_m": jm["elevation"]}
S["meta"]["weather_cbd"] = {"lat": jc["latitude"], "lon": jc["longitude"], "elevation_m": jc["elevation"]}
S["meta"]["wb_range_main"] = [float(Tw_m.min()), float(Tw_m.max())]
S["meta"]["rh_min_main"] = float(RH_m.min())

A = {}
main_ev = {}


def config(name, Tvar, q_heat, q_dem, p_thr, abs_heat=None):
    th = abs_heat if abs_heat is not None else thr(Tvar, q_heat)
    td = thr(D, q_dem)
    Hev = Tvar >= th; Dev = D >= td; Pev = P >= p_thr
    r, ev = coincidence(Hev, Dev, Pev)
    r["thresholds"] = {"heat": float(th), "demand_MW": float(td), "price": p_thr}
    A[name] = r
    return r, ev


r, ev = config("main_dry_q95", T_m, 95, 95, 300)
main_ev = ev
config("heat35_dem95", T_m, None, 95, 300, abs_heat=35.0)
config("wetbulb_q95", Tw_m, 95, 95, 300)
config("dry_q90", T_m, 90, 90, 300)
config("dry_q975", T_m, 97.5, 97.5, 300)
config("price100", T_m, 95, 95, 100)
config("price1000", T_m, 95, 95, 1000)
config("cbd_dry_q95", T_c, 95, 95, 300)
config("cbd_wetbulb_q95", Tw_c, 95, 95, 300)
S["analysis1"] = A
S["analysis1"]["summer_price_stats"] = {"mean": float(P.mean()), "median": float(np.median(P)),
                                        "max": float(P.max()), "p95": float(thr(P, 95)),
                                        "share_ge100": float((P >= 100).mean()), "share_ge300": float((P >= 300).mean()),
                                        "share_ge1000": float((P >= 1000).mean())}

# per-summer counts, main configuration
Hev, Dev, Pev = main_ev[0] > 0, main_ev[1] > 0, main_ev[2] > 0
per = {}
for y in range(2019, 2025):
    m = sy == y
    per[f"{y}-{str(y + 1)[2:]}"] = {"hours": int(m.sum()), "heat": int((Hev & m).sum()), "demand": int((Dev & m).sum()),
                                    "price": int((Pev & m).sum()), "heat_demand": int((Hev & Dev & m).sum()),
                                    "heat_price": int((Hev & Pev & m).sum()), "demand_price": int((Dev & Pev & m).sum()),
                                    "triple": int((Hev & Dev & Pev & m).sum())}
S["analysis1"]["per_summer_main"] = per


# stricter null: independence conditional on hour of day (removes the shared diurnal cycle)
def stratified(Hev, Dev, Pev):
    E = np.zeros((7, nd, 24))
    evs = [Hev, Dev, Pev, Hev & Dev, Hev & Pev, Dev & Pev, Hev & Dev & Pev]
    for k, e in enumerate(evs):
        E[k, day_idx, hod] = e
    def calc(Ec):                       # Ec: (7, ..., 24) counts, nd days each
        nn = Ec.shape[1] if Ec.ndim == 3 else None
    res = {}
    tot = E.sum(1)                      # (7, 24) counts per hour of day
    pH, pD, pP = tot[0] / nd, tot[1] / nd, tot[2] / nd
    exp = {"heat_demand": (nd * pH * pD).sum(), "heat_price": (nd * pH * pP).sum(),
           "demand_price": (nd * pD * pP).sum(), "triple": (nd * pH * pD * pP).sum()}
    obs = {"heat_demand": tot[3].sum(), "heat_price": tot[4].sum(), "demand_price": tot[5].sum(), "triple": tot[6].sum()}
    bt = np.stack([E[k][BI].sum(1) for k in range(7)])     # (7, NB, 24)
    bH, bD, bP = bt[0] / nd, bt[1] / nd, bt[2] / nd
    bexp = {"heat_demand": (nd * bH * bD).sum(1), "heat_price": (nd * bH * bP).sum(1),
            "demand_price": (nd * bD * bP).sum(1), "triple": (nd * bH * bD * bP).sum(1)}
    bobs = {"heat_demand": bt[3].sum(1), "heat_price": bt[4].sum(1), "demand_price": bt[5].sum(1), "triple": bt[6].sum(1)}
    for k in exp:
        with np.errstate(divide="ignore", invalid="ignore"):
            br = bobs[k] / bexp[k]
        br = br[np.isfinite(br)]
        res[k] = {"n_obs": int(obs[k]), "exp_count": float(exp[k]), "ratio": float(obs[k] / exp[k]), "ratio_ci95": ci(br)}
    return res

S["analysis1"]["hour_of_day_stratified_null_main"] = stratified(Hev, Dev, Pev)
_c = lambda e: np.bincount(hod[e], minlength=24) / nd
S["analysis1"]["triple_expected_by_hod_stratified"] = (nd * _c(Hev) * _c(Dev) * _c(Pev)).tolist()
for k, v in S["analysis1"]["hour_of_day_stratified_null_main"].items():
    print("stratified", k, v)

# hour-of-day distributions
trip = Hev & Dev & Pev
S["analysis1"]["triple_hour_of_day_counts"] = np.bincount(hod[trip], minlength=24).tolist()
S["analysis1"]["price_hours_on_heat_hours_by_hod"] = np.bincount(hod[Hev & Pev], minlength=24).tolist()
S["analysis1"]["price_hours_not_heat_by_hod"] = np.bincount(hod[~Hev & Pev], minlength=24).tolist()
S["analysis1"]["heat_hours_by_hod"] = np.bincount(hod[Hev], minlength=24).tolist()
S["analysis1"]["demand_hours_by_hod"] = np.bincount(hod[Dev], minlength=24).tolist()
S["analysis1"]["price_hours_by_hod"] = np.bincount(hod[Pev], minlength=24).tolist()
# hot days: days with at least one heat hour
hot_day = np.bincount(day_idx, weights=Hev, minlength=nd) > 0
S["analysis1"]["n_hot_days"] = int(hot_day.sum())
hd = hot_day[day_idx]
S["analysis1"]["price_hours_hot_days_by_hod"] = np.bincount(hod[Pev & hd], minlength=24).tolist()
S["analysis1"]["price_hours_other_days_by_hod"] = np.bincount(hod[Pev & ~hd], minlength=24).tolist()
S["analysis1"]["hours_hot_days"] = int(hd.sum())
ev_h = (hod >= 17) & (hod <= 20)
S["analysis1"]["share_triple_in_17_20h"] = float((trip & ev_h).sum() / max(trip.sum(), 1))
S["analysis1"]["share_price_stress_in_17_20h"] = float((Pev & ev_h).sum() / max(Pev.sum(), 1))
S["analysis1"]["share_price_on_heat_in_17_20h"] = float((Pev & Hev & ev_h).sum() / max((Pev & Hev).sum(), 1))
S["analysis1"]["share_heat_hours_in_12_17h"] = float((Hev & (hod >= 12) & (hod <= 17)).sum() / Hev.sum())

# ------------------------------------------------------------------ Analysis 2
yr_i = start.astype("datetime64[Y]").astype(int) + 1970
mo_i = (start.astype("datetime64[M]").astype(int) % 12) + 1
hod_i = (start - start.astype("datetime64[D]")).astype("timedelta64[h]").astype(int)
w = dur.astype(float)
neg = rrp < 0
hi = rrp >= 300
years = list(range(2019, 2026))
B = {"definition": "shares are time-weighted (minutes) so 30-min and 5-min intervals count by duration; hour of day is interval start"}
by = {}
for y in years:
    m = yr_i == y
    ent = {"minutes": float(w[m].sum()), "intervals": int(m.sum()),
           "neg_share": float(w[m & neg].sum() / w[m].sum()), "hi_share": float(w[m & hi].sum() / w[m].sum()),
           "neg_share_by_hod": [], "hi_share_by_hod": [], "mean_price_by_hod": []}
    for h in range(24):
        mh = m & (hod_i == h)
        ent["neg_share_by_hod"].append(float(w[mh & neg].sum() / w[mh].sum()))
        ent["hi_share_by_hod"].append(float(w[mh & hi].sum() / w[mh].sum()))
        ent["mean_price_by_hod"].append(float((w[mh] * rrp[mh]).sum() / w[mh].sum()))
    by[str(y)] = ent
B["by_year"] = by
# season
seas = np.select([np.isin(mo_i, [12, 1, 2]), np.isin(mo_i, [3, 4, 5]), np.isin(mo_i, [6, 7, 8])], [0, 1, 2], 3)
sn = ["DJF summer", "MAM autumn", "JJA winter", "SON spring"]
B["season_all_years"] = {}
for k in range(4):
    m = seas == k
    B["season_all_years"][sn[k]] = {"neg_share": float(w[m & neg].sum() / w[m].sum()),
                                    "neg_intervals": int((m & neg).sum()),
                                    "neg_minutes_share_of_all_neg": float(w[m & neg].sum() / w[neg].sum()),
                                    "hi_share": float(w[m & hi].sum() / w[m].sum())}
B["season_by_year_neg_share"] = {}
for y in range(2019, 2025):
    B["season_by_year_neg_share"][str(y)] = {sn[k]: float(w[(seas == k) & (yr_i == y) & neg].sum() / w[(seas == k) & (yr_i == y)].sum())
                                             for k in range(4)}
# season-by-hour for midday negative (spring)
B["spring_midday_neg_share_by_year"] = {}
mid = (hod_i >= 10) & (hod_i <= 14)
eve = (hod_i >= 17) & (hod_i <= 19)
for y in years:
    m = (yr_i == y) & (seas == 3) & mid
    B["spring_midday_neg_share_by_year"][str(y)] = float(w[m & neg].sum() / w[m].sum()) if m.any() else None

# windows with day-block bootstrap by year
day_i = start.astype("datetime64[D]")
Wn = {}
for y in years:
    m = yr_i == y
    ud2, di = np.unique(day_i[m], return_inverse=True)
    nd2 = len(ud2)
    comp = {}
    def agg(mask, flag=None):
        ww = w[m] * mask[m]
        if flag is not None:
            ww = ww * flag[m]
        return np.bincount(di, weights=ww, minlength=nd2)
    comp["mid_min"] = agg(mid); comp["mid_neg"] = agg(mid, neg); comp["mid_hi"] = agg(mid, hi)
    comp["eve_min"] = agg(eve); comp["eve_neg"] = agg(eve, neg); comp["eve_hi"] = agg(eve, hi)
    comp["mid_pw"] = agg(mid, None) * 0 + np.bincount(di, weights=w[m] * mid[m] * rrp[m], minlength=nd2)
    comp["eve_pw"] = np.bincount(di, weights=w[m] * eve[m] * rrp[m], minlength=nd2)
    bi = rng.integers(0, nd2, size=(NB, nd2))
    tot = {k: v.sum() for k, v in comp.items()}
    bt = {k: v[bi].sum(1) for k, v in comp.items()}
    e = {}
    for nm, num, den in [("midday_neg", "mid_neg", "mid_min"), ("midday_hi", "mid_hi", "mid_min"),
                         ("evening_neg", "eve_neg", "eve_min"), ("evening_hi", "eve_hi", "eve_min"),
                         ("midday_mean_price", "mid_pw", "mid_min"), ("evening_mean_price", "eve_pw", "eve_min")]:
        e[nm] = {"value": float(tot[num] / tot[den]), "ci95": ci(bt[num] / bt[den])}
    Wn[str(y)] = e
B["windows_by_year"] = Wn
# H1 only (Jan-Jun) for comparability with 2025
H1 = {}
for y in years:
    m = (yr_i == y) & (mo_i <= 6)
    H1[str(y)] = {"midday_neg": float(w[m & mid & neg].sum() / w[m & mid].sum()),
                  "evening_hi": float(w[m & eve & hi].sum() / w[m & eve].sum()),
                  "midday_hi": float(w[m & mid & hi].sum() / w[m & mid].sum()),
                  "evening_neg": float(w[m & eve & neg].sum() / w[m & eve].sum())}
B["windows_H1_by_year"] = H1


# trend 2019-2024: OLS slope per year, bootstrap over days within each year
def slope(vals):
    x = np.arange(2019, 2025)
    return np.polyfit(x, vals, 1)[0]


trend = {}
yrs6 = [str(y) for y in range(2019, 2025)]
for nm in ["midday_neg", "midday_hi", "evening_neg", "evening_hi", "midday_mean_price", "evening_mean_price"]:
    vals = [Wn[y][nm]["value"] for y in yrs6]
    # reconstruct bootstrap draws by re-running: use CI-free approach with fresh draws per year
    trend[nm] = {"values": vals, "slope_per_year": float(slope(vals)), "change_2019_2024": vals[-1] - vals[0]}
# bootstrap the slopes (fresh draws, per-year day resampling)
bs = {nm: np.zeros(NB) for nm in trend}
bd = {nm: np.zeros(NB) for nm in trend}
tmp = {nm: [] for nm in trend}
for y in range(2019, 2025):
    m = yr_i == y
    ud2, di = np.unique(day_i[m], return_inverse=True)
    nd2 = len(ud2)
    bi = rng.integers(0, nd2, size=(NB, nd2))
    def a(mask, flag=None, price=False):
        ww = w[m] * mask[m]
        if flag is not None:
            ww = ww * flag[m]
        if price:
            ww = ww * rrp[m]
        return np.bincount(di, weights=ww, minlength=nd2)[bi].sum(1)
    mm, em = a(mid), a(eve)
    tmp["midday_neg"].append(a(mid, neg) / mm); tmp["midday_hi"].append(a(mid, hi) / mm)
    tmp["evening_neg"].append(a(eve, neg) / em); tmp["evening_hi"].append(a(eve, hi) / em)
    tmp["midday_mean_price"].append(a(mid, price=True) / mm); tmp["evening_mean_price"].append(a(eve, price=True) / em)
xs = np.arange(2019, 2025)
xc = xs - xs.mean()
for nm in trend:
    arr = np.array(tmp[nm])                    # (6, NB)
    sl = (xc[:, None] * arr).sum(0) / (xc ** 2).sum()
    trend[nm]["slope_ci95"] = ci(sl)
    trend[nm]["change_ci95"] = ci(arr[-1] - arr[0])
B["trend_2019_2024"] = trend

# ---- comparability check: 30-min trading-interval basis for every year (5-min data averaged to 30 min)
s30 = start.astype("datetime64[m]").astype(np.int64)
b30 = (s30 // 30)
ub, ib = np.unique(b30, return_inverse=True)
w30 = np.bincount(ib, weights=w)
p30 = np.bincount(ib, weights=w * rrp) / w30
st30 = (ub * 30).astype("datetime64[m]")
y30 = st30.astype("datetime64[Y]").astype(int) + 1970
h30 = (st30 - st30.astype("datetime64[D]")).astype("timedelta64[h]").astype(int)
d30 = st30.astype("datetime64[D]")
neg30, hi30 = p30 < 0, p30 >= 300
mid30 = (h30 >= 10) & (h30 <= 14); eve30 = (h30 >= 17) & (h30 <= 19)
B30 = {"definition": "5-min prices averaged to 30-min trading intervals; share of 30-min intervals", "by_year": {}}
for y in years:
    m = y30 == y
    ent = {"intervals": int(m.sum()), "neg_share": float(neg30[m].mean()), "hi_share": float(hi30[m].mean()),
           "neg_share_by_hod": [float(neg30[m & (h30 == h)].mean()) for h in range(24)],
           "hi_share_by_hod": [float(hi30[m & (h30 == h)].mean()) for h in range(24)],
           "mean_price_by_hod": [float(p30[m & (h30 == h)].mean()) for h in range(24)]}
    ud3, di3 = np.unique(d30[m], return_inverse=True)
    bi3 = rng.integers(0, len(ud3), size=(NB, len(ud3)))
    def share(mask, flag):
        num = np.bincount(di3, weights=(mask & flag)[m].astype(float), minlength=len(ud3))[bi3].sum(1)
        den = np.bincount(di3, weights=mask[m].astype(float), minlength=len(ud3))[bi3].sum(1)
        return float((mask & flag)[m].sum() / mask[m].sum()), ci(num / den)
    for nm, mk, fl in [("midday_neg", mid30, neg30), ("midday_hi", mid30, hi30), ("evening_neg", eve30, neg30), ("evening_hi", eve30, hi30)]:
        v, c = share(mk, fl)
        ent[nm] = {"value": v, "ci95": c}
    B30["by_year"][str(y)] = ent
B["comparable_30min"] = B30
for y in years:
    e = B30["by_year"][str(y)]
    print("30min", y, {k: (round(e[k]["value"], 4), [round(x, 4) for x in e[k]["ci95"]]) for k in ["midday_neg", "midday_hi", "evening_neg", "evening_hi"]}, round(e["neg_share"], 4), round(e["hi_share"], 4))
S["analysis2"] = B

with open(OUT, "w") as f:
    json.dump(S, f, indent=1)
print("written", OUT)


def pr(name):
    r = A[name]
    print(f"== {name}: thr {r['thresholds']} n={r['n_hours']} marg H={r['freq_heat']:.4f} D={r['freq_demand']:.4f} P={r['freq_price']:.4f}")
    for k in ["heat_demand", "heat_price", "demand_price", "triple"]:
        q = r[k]
        print(f"   {k}: obs {q['n_obs']} ({q['obs_per1000']:.2f}/1000) exp {q['exp_per1000']:.3f}/1000 ratio {q['ratio']} ci {q['ratio_ci95']}")
    print("   P(price|heat)", r["p_price_given_heat"])


for n in A:
    if n != "summer_price_stats" and n != "per_summer_main" and isinstance(A[n], dict) and "thresholds" in A[n]:
        pr(n)
print(json.dumps({k: v for k, v in S["analysis1"].items() if k not in A}, indent=0)[:6000])
print(S["meta"])
