"""Pre-registered regressions for families A and B, plus the supplementary variants.
usage: python -I b2_tests.py <data_dir> <results_dir>"""
import sys
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import *
from stats import nw_slope, placebo_p_slope, bh, rng_for

data, res = Path(sys.argv[1]), Path(sys.argv[2]); res.mkdir(parents=True, exist_ok=True)
price = pl.read_parquet(data / "price.parquet").select("date", "close")
A = pl.read_parquet(data / "panel_A.parquet")
B = pl.read_parquet(data / "panel_B.parquet")
lp = dict(zip(price["date"].to_list(), np.log(price["close"].to_numpy())))
from datetime import timedelta


def fwd(dates, h, entry_offset):
    """ln P(D+entry_offset+h) - ln P(D+entry_offset); NaN when a price is missing."""
    out = np.full(len(dates), np.nan)
    for i, d in enumerate(dates):
        a, b = lp.get(d + timedelta(days=entry_offset)), lp.get(d + timedelta(days=entry_offset + h))
        if a is not None and b is not None:
            out[i] = b - a
    return out


def past(dates, k, entry_offset):
    """ln P(D+entry_offset) - ln P(D+entry_offset-k): known at entry."""
    out = np.full(len(dates), np.nan)
    for i, d in enumerate(dates):
        a, b = lp.get(d + timedelta(days=entry_offset - k)), lp.get(d + timedelta(days=entry_offset))
        if a is not None and b is not None:
            out[i] = b - a
    return out


def one_test(name, dates, x, y, h, placebo=True, subperiods=()):
    ok = np.isfinite(x) & np.isfinite(y)
    xs, ys, ds = x[ok], y[ok], np.array(dates)[ok]
    b, t = nw_slope(xs, ys, h + 5)
    row = {"test": name, "h": h, "n": int(ok.sum()), "first": str(ds[0]), "last": str(ds[-1]), "slope_pct_per_sd": 100 * b, "t_nw": t,
           "corr": float(np.corrcoef(xs, ys)[0, 1])}
    if placebo:
        p, share196, mean_t = placebo_p_slope(xs, ys, h + 5, rng_for(name + f":h{h}", SEED), N_PLACEBO)
        row |= {"p_placebo": p, "placebo_share_abs_t_gt_1.96": share196, "placebo_mean_t": mean_t}
    for label, a, z in subperiods:
        m = (ds >= a) & (ds <= z)
        if m.sum() > 200:
            bb, tt = nw_slope(xs[m], ys[m], h + 5)
            row[f"t_{label}"] = tt
    # non-overlapping periods (every h-th day, all phases): median t with plain OLS errors
    if h > 1:
        ts = []
        for ph in range(h):
            idx = np.arange(ph, len(xs), h)
            if len(idx) > 30:
                ts.append(nw_slope(xs[idx], ys[idx], 0)[1])
        row["t_nonoverlap_median"] = float(np.median(ts)); row["n_nonoverlap"] = int(len(xs) // h)
    return row


rows = []
# ---------- family A ----------
dA = A["date"].to_list()
for sample, first, need_rt, subs in (("V", V_FIRST_SIGNAL_DAY, True, SUBPERIODS_V), ("L", L_FIRST_SIGNAL_DAY, False, SUBPERIODS_L)):
    mask = np.array([(d >= first) and (d <= A_LAST_SIGNAL_DAY) for d in dA])
    if need_rt:
        mask &= A["rt_ok"].to_numpy()
    dates = [d for d, m in zip(dA, mask) if m]
    for c in COHORTS:
        for tr in ("d1", "d7"):
            x = A[f"rz_{tr}_{c}"].to_numpy()[mask]
            for h in HORIZONS:
                r = one_test(f"A:{sample}:{c}:{tr}", dates, x, fwd(dates, h, 1), h, subperiods=subs)
                rows.append(r | {"family": "A", "sample": sample, "cohort": c, "transform": tr, "variant": "primary"})
                # supplementary: own-node timing (entry at the close of D) and the same-day relation
                r2 = one_test(f"A:{sample}:{c}:{tr}:own_node", dates, x, fwd(dates, h, 0), h, placebo=False)
                rows.append(r2 | {"family": "A", "sample": sample, "cohort": c, "transform": tr, "variant": "own_node"})
            r3 = one_test(f"A:{sample}:{c}:{tr}:same_day", dates, x, fwd(dates, 1, -1), 1, placebo=False)
            rows.append(r3 | {"family": "A", "sample": sample, "cohort": c, "transform": tr, "variant": "same_day"})
# ---------- family B ----------
dB = B["date"].to_list()
mask = np.array([d >= L_FIRST_SIGNAL_DAY for d in dB])
dates = [d for d, m in zip(dB, mask) if m]
x = B["rz"].to_numpy()[mask]
for h in HORIZONS:
    rows.append(one_test("B:L:spent365", dates, x, fwd(dates, h, 1), h, subperiods=SUBPERIODS_L + (("2026", date(2026, 1, 1), date(2026, 12, 31)),)) | {"family": "B", "sample": "L", "cohort": "spent365", "transform": "level", "variant": "primary"})
    rows.append(one_test("B:L:spent365:free_source_lag", dates, x, fwd(dates, h, 5), h, placebo=False) | {"family": "B", "sample": "L", "cohort": "spent365", "transform": "level", "variant": "free_source_lag"})
rows.append(one_test("B:L:spent365:same_day", dates, x, fwd(dates, 1, -1), 1, placebo=False) | {"family": "B", "sample": "L", "cohort": "spent365", "transform": "level", "variant": "same_day"})

df = pl.DataFrame(rows, infer_schema_length=None)
# Benjamini-Hochberg inside each pre-registered family and sample, primary variant only
parts = []
for (fam, smp), g in df.filter(pl.col("variant") == "primary").group_by(["family", "sample"], maintain_order=True):
    rej, q = bh(g["p_placebo"].to_numpy(), 0.10)
    parts.append(g.with_columns(q_bh=pl.Series(q), bh_reject=pl.Series(rej)))
prim = pl.concat(parts)
df = df.join(prim.select("test", "h", "q_bh", "bh_reject"), on=["test", "h"], how="left")
df.write_csv(res / "tests.csv")

# ---------- supplementary: price controls (statsmodels HAC) ----------
import statsmodels.api as sm
rows = []
for sample, first, need_rt in (("V", V_FIRST_SIGNAL_DAY, True), ("L", L_FIRST_SIGNAL_DAY, False)):
    mask = np.array([(d >= first) and (d <= A_LAST_SIGNAL_DAY) for d in dA])
    if need_rt:
        mask &= A["rt_ok"].to_numpy()
    dates = [d for d, m in zip(dA, mask) if m]
    m7, m30 = past(dates, 7, 1), past(dates, 30, 1)
    for c in COHORTS:
        for tr in ("d1", "d7"):
            x = A[f"rz_{tr}_{c}"].to_numpy()[mask]
            for h in HORIZONS:
                y = fwd(dates, h, 1)
                ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(m7) & np.isfinite(m30)
                X = np.column_stack([x[ok], (m7[ok] - m7[ok].mean()) / m7[ok].std(), (m30[ok] - m30[ok].mean()) / m30[ok].std()])
                fit = sm.OLS(y[ok], sm.add_constant(X)).fit(cov_type="HAC", cov_kwds={"maxlags": h + 5})
                r2 = float(np.corrcoef(x[ok], sm.OLS(x[ok], sm.add_constant(X[:, 1:])).fit().fittedvalues)[0, 1] ** 2)
                rows.append({"sample": sample, "cohort": c, "transform": tr, "h": h, "n": int(ok.sum()), "slope_pct_per_sd": 100 * fit.params[1], "t_with_controls": float(fit.tvalues[1]),
                             "signal_r2_on_price": r2})
pl.DataFrame(rows).write_csv(res / "tests_price_controls.csv")
print("wrote", res / "tests.csv", df.height, "rows")
