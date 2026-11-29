"""Pre-registered regressions for the altcoin extension: per asset, pooled, and the supplementary variants.
usage: python -I d4_tests_alts.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import SEED, HORIZONS, N_PLACEBO
from config_alts import *
from stats import nw_slope, placebo_p_slope, bh, rng_for

data, res = Path(sys.argv[1]), Path(sys.argv[2]); res.mkdir(parents=True, exist_ok=True)
alts = data / "alts"
lp = {a: dict(zip(*(lambda p: (p["date"].to_list(), np.log(p["close"].to_numpy())))(pl.read_parquet(alts / f"{a}_price.parquet")))) for a in ASSETS}
btc = pl.read_parquet(data / "price.parquet"); lp["btc"] = dict(zip(btc["date"].to_list(), np.log(btc["close"].to_numpy())))
V = {a: pl.read_parquet(alts / f"{a}_panel_V.parquet") for a in ASSETS}
L = {a: pl.read_parquet(alts / f"{a}_panel_L.parquet") for a in ASSETS}


def fwd(a, dates, h, off=1):
    m = lp[a]; out = np.full(len(dates), np.nan)
    for i, d in enumerate(dates):
        x, y = m.get(d + timedelta(days=off)), m.get(d + timedelta(days=off + h))
        if x is not None and y is not None:
            out[i] = y - x
    return out


def t_only(x, y, h):
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 100:
        return np.nan, np.nan, 0
    b, t = nw_slope(x[ok], y[ok], h + 5)
    return b, t, int(ok.sum())


rows = []
# ---------- per asset ----------
for sample, panels in (("V", V), ("L", L)):
    for a in ASSETS:
        P = panels[a]; dates = P["date"].to_list(); darr = np.array(dates)
        for c in COHORTS_ALT:
            for tr in ("d1", "d7"):
                x = P[f"rz_{tr}_{c}"].to_numpy().astype(float)
                for h in HORIZONS:
                    y = fwd(a, dates, h)
                    ok = np.isfinite(x) & np.isfinite(y)
                    xs, ys, ds = x[ok], y[ok], darr[ok]
                    b, t = nw_slope(xs, ys, h + 5)
                    name = f"C:{sample}:{a}:{c}:{tr}"
                    p, share196, _ = placebo_p_slope(xs, ys, h + 5, rng_for(name + f":h{h}", SEED), N_PLACEBO)
                    row = {"sample": sample, "asset": a, "cohort": c, "transform": tr, "h": h, "n": int(ok.sum()), "first": str(ds[0]), "last": str(ds[-1]),
                           "slope_pct_per_sd": 100 * b, "t_nw": t, "p_placebo": p, "placebo_share_abs_t_gt_1.96": share196}
                    if sample == "V":
                        for label, lo, hi in SUB_V:
                            m = (ds >= lo) & (ds <= hi)
                            row[f"t_{label}"] = nw_slope(xs[m], ys[m], h + 5)[1]
                        row["t_own_node"] = t_only(x, fwd(a, dates, h, 0), h)[1]
                        row["t_rel_btc"] = t_only(x, y - fwd("btc", dates, h), h)[1]
                    rows.append(row)
df = pl.DataFrame(rows, infer_schema_length=None)
parts = []
for (smp,), g in df.group_by(["sample"], maintain_order=True):
    rej, q = bh(g["p_placebo"].to_numpy(), 0.10)
    parts.append(g.with_columns(q_bh=pl.Series(q), bh_reject=pl.Series(rej)))
df = pl.concat(parts)
df.write_csv(res / "alts_tests.csv")

# ---------- pooled, sample V, on the common calendar ----------
cal = [V_FIRST + timedelta(days=i) for i in range((LAST - V_FIRST).days + 1)]
pos = {d: i for i, d in enumerate(cal)}


def cal_array(a, col):
    out = np.full(len(cal), np.nan)
    P = V[a]
    for d, v in zip(P["date"].to_list(), P[col].to_numpy().astype(float)):
        out[pos[d]] = v
    return out


def mean_t(X, Y, h):
    ts = []
    for xa, ya in zip(X, Y):
        ok = np.isfinite(xa) & np.isfinite(ya)
        ts.append(nw_slope(xa[ok], ya[ok], h + 5)[1])
    return float(np.mean(ts)), ts


prow = []
for kind in ("usd", "rel_btc"):
    for c in COHORTS_ALT:
        for tr in ("d1", "d7"):
            X = [cal_array(a, f"rz_{tr}_{c}") for a in ASSETS]
            for h in HORIZONS:
                Y = [fwd(a, cal, h) - (fwd("btc", cal, h) if kind == "rel_btc" else 0.0) for a in ASSETS]
                m0, ts = mean_t(X, Y, h)
                rng = rng_for(f"C:pooled:{kind}:{c}:{tr}:h{h}", SEED)
                ks = rng.integers(60, len(cal) - 60, size=N_PLACEBO)
                ms = np.array([mean_t([np.roll(xa, k) for xa in X], Y, h)[0] for k in ks])
                p = (1 + np.sum(np.abs(ms) >= abs(m0))) / (N_PLACEBO + 1)
                prow.append({"kind": kind, "cohort": c, "transform": tr, "h": h, "mean_t": m0, "p_placebo": p, "placebo_sd_of_mean_t": float(ms.std()),
                             "n_assets_positive": int(sum(t > 0 for t in ts)), **{f"t_{a}": t for a, t in zip(ASSETS, ts)}})
pooled = pl.DataFrame(prow)
parts = []
for (kind,), g in pooled.group_by(["kind"], maintain_order=True):
    rej, q = bh(g["p_placebo"].to_numpy(), 0.10)
    parts.append(g.with_columns(q_bh=pl.Series(q), bh_reject=pl.Series(rej)))
pl.concat(parts).write_csv(res / "alts_pooled.csv")
print("wrote alts_tests.csv", df.height, "rows; alts_pooled.csv", pooled.height, "rows")
