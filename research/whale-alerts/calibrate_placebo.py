"""Calibration of the day-shift placebo on synthetic alerts (no network): share of p < 0.05 under the null, power for a planted effect.
usage: python calibrate_placebo.py <btc_triggers.csv.gz> <simulations>"""
import csv, gzip, datetime as dt, sys
import numpy as np
import wa_common as C
import p1_event_study as P

rng = np.random.default_rng(11)
start = int((C.START - dt.timedelta(days=62)).timestamp() * 1000)
n = int((dt.datetime(2026, 11, 29, tzinfo=C.UTC).timestamp() * 1000 - start) // 60000)
t0, t1 = int(C.START.timestamp()), int(dt.datetime(2026, 11, 28, tzinfo=C.UTC).timestamp())
ts_tr = np.array(sorted(int(r["s_star_ms"]) // 1000 for r in csv.DictReader(gzip.open(sys.argv[1], "rt"))))


class M:
    pass


def make_market():
    m = P.Minutes.__new__(P.Minutes)
    vol = np.exp(0.6 * np.convolve(rng.normal(size=n // 1440 + 61), np.ones(60) / np.sqrt(60), mode="valid")[: n // 1440 + 1])   # slow daily volatility
    r = rng.standard_t(4, size=n) * 0.0005 * np.repeat(vol, 1440)[:n]
    m.start_ms, m.open = start, 20000 * np.exp(np.cumsum(r)); m.n = n; m.lo = np.log(m.open)
    return m


def make_alerts(N=6000):
    days = rng.integers(0, (t1 - t0) // 86400, size=N // 8)
    return np.sort(np.concatenate([t0 + dd * 86400 + rng.integers(8 * 3600, 20 * 3600) + rng.integers(0, 3 * 3600, size=8) for dd in days]))   # 8 alerts within 3 hours


res = {H: [] for H in P.H_MIN}; res_plant = {H: [] for H in P.H_MIN}; fast = {5: [], 15: [], 60: []}
for s in range(int(sys.argv[2])):
    mk = make_market(); t = make_alerts(); d = rng.choice([-1.0, 1.0], size=len(t))
    e = mk.idx(t // 60) + 1
    for H in P.H_MIN:
        res[H].append(P.placebo(mk, e, d, H)[1])
    # planted: 2 bps in the copy direction over the first 5 minutes after entry
    lo2 = mk.lo.copy()
    for ei, di in zip(e, d):
        lo2[ei + 1: ei + 6] += di * 0.00004 * np.arange(1, 6)
        lo2[ei + 6:] += di * 0.0002
    mk2 = P.Minutes.__new__(P.Minutes); mk2.start_ms, mk2.n, mk2.lo, mk2.open = start, n, lo2, np.exp(lo2)
    for H in P.H_MIN:
        res_plant[H].append(P.placebo(mk2, e, d, H)[1])
    span = (t >= ts_tr[0]) & (t <= ts_tr[-1] - 3600)
    for w in fast:
        def hit(tt):
            i = np.searchsorted(ts_tr, tt, side="right")
            return (i < len(ts_tr)) & (ts_tr[np.minimum(i, len(ts_tr) - 1)] <= tt + w * 60)
        obs = hit(t[span]).mean(); sh = []
        for k in P.SHIFTS:
            tk = t[span] + k * 86400; ok = (tk >= ts_tr[0]) & (tk <= ts_tr[-1] - 3600)
            sh.append(hit(tk[ok]).mean())
        sh = np.array(sh); fast[w].append((1 + np.sum(sh >= obs)) / (len(sh) + 1))
print("null: share of placebo p < 0.05 by hold:", {H: round(float(np.mean(np.array(v) < 0.05)), 3) for H, v in res.items()}, "| p <= 0.0165:", {H: round(float(np.mean(np.array(v) <= 0.0166)), 3) for H, v in res.items()})
print("planted +2 bps over 5 min: share detected at p < 0.05:", {H: round(float(np.mean(np.array(v) < 0.05)), 3) for H, v in res_plant.items()})
print("fast-move test under the null: share p < 0.05:", {w: round(float(np.mean(np.array(v) < 0.05)), 3) for w, v in fast.items()})
