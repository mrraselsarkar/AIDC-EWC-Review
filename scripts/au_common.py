"""Shared loaders for the Australian NSW1 analyses (AEMO price and demand, ERA5 via Open-Meteo).
Downloaded files are read as data only. All times are NEM time (AEST, UTC+10, no daylight saving).
"""
import csv
import glob
import json
import os
import numpy as np

AEMO_DIR = r"c:\My PC\Reviews\2\paper\review\data\aemo"
WX_DIR = r"c:\My PC\Reviews\2\paper\review\data\weather"


def load_aemo():
    """Interval start (datetime64[m]), interval length (min), demand (MW), RRP (AUD/MWh).
    SETTLEMENTDATE is the interval end; the length of each interval is the gap to the previous
    end (30 min before 1 Oct 2021, 5 min after), so the change of resolution needs no special case."""
    ends, dem, rrp = [], [], []
    files = sorted(glob.glob(os.path.join(AEMO_DIR, "PRICE_AND_DEMAND_*_NSW1.csv")))
    for fn in files:
        with open(fn, newline="") as f:
            for r in csv.DictReader(f):
                ends.append(r["SETTLEMENTDATE"].replace("/", "-").replace(" ", "T")[:16])
                dem.append(float(r["TOTALDEMAND"]))
                rrp.append(float(r["RRP"]))
    ends = np.array(ends, dtype="datetime64[m]")
    dem = np.array(dem); rrp = np.array(rrp)
    o = np.argsort(ends, kind="stable")
    ends, dem, rrp = ends[o], dem[o], rrp[o]
    keep = np.concatenate([[True], np.diff(ends) > np.timedelta64(0, "m")])   # drop duplicate stamps
    ends, dem, rrp = ends[keep], dem[keep], rrp[keep]
    gap = np.diff(ends).astype("timedelta64[m]").astype(int)
    dur = np.empty(len(ends), dtype=int)
    dur[1:] = gap
    dur[0] = 30                                  # first row (00:30 on 1 Jan 2019)
    dur = np.where(dur > 30, np.where(ends < np.datetime64("2021-10-01T00:05"), 30, 5), dur)  # gap guard
    start = ends - dur.astype("timedelta64[m]")
    return start, dur, dem, rrp, files


def hourly(start, dur, dem, rrp):
    """Hourly series, hour start in NEM time: time-weighted mean price, time-weighted mean demand.
    Returns hour (datetime64[h]), price, demand, covered minutes."""
    h = start.astype("datetime64[h]")
    uh, inv = np.unique(h, return_inverse=True)
    w = dur.astype(float)
    cov = np.bincount(inv, weights=w)
    p = np.bincount(inv, weights=w * rrp) / cov
    d = np.bincount(inv, weights=w * dem) / cov
    return uh, p, d, cov


def stull_wb(T, RH):
    """Wet-bulb temperature (deg C) from dry-bulb T (deg C) and RH (%), Stull (2011)."""
    return (T * np.arctan(0.151977 * np.sqrt(RH + 8.313659)) + np.arctan(T + RH)
            - np.arctan(RH - 1.676331) + 0.00391838 * RH ** 1.5 * np.arctan(0.023101 * RH)
            - 4.686035)


def load_weather(site="main"):
    with open(os.path.join(WX_DIR, f"era5_{site}.json")) as f:
        j = json.load(f)
    h = j["hourly"]
    t = np.array(h["time"], dtype="datetime64[m]").astype("datetime64[h]")
    T = np.array(h["temperature_2m"], dtype=float)
    RH = np.array(h["relative_humidity_2m"], dtype=float)
    Td = np.array(h["dew_point_2m"], dtype=float)
    return t, T, RH, Td, stull_wb(T, RH), j
