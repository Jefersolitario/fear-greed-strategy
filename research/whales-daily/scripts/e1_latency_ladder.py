"""Post-hoc review of timing: how the relation between a day's whale balance change and returns decays with delay.
Lag 0 = the same UTC day as the balance change (not tradeable from daily data: an upper bound for a faster trader).
Lag 1 = the next day (trade at the close of D, zero latency). Lag 2 = what the study traded (close of D+1). Lag 3 = one day later.
usage: python -I e1_latency_ladder.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import COHORTS, V_FIRST_SIGNAL_DAY, L_FIRST_SIGNAL_DAY, A_LAST_SIGNAL_DAY, SEED
from config_alts import ASSETS, COHORTS_ALT
from stats import nw_slope, rng_for
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_float_precision(2)
data, res = Path(sys.argv[1]), Path(sys.argv[2])
LAGS = (0, 1, 2, 3)


def load(coin, sample):
    if coin == "btc":
        P = pl.read_parquet(data / "panel_A.parquet")
        first = V_FIRST_SIGNAL_DAY if sample == "V" else L_FIRST_SIGNAL_DAY
        P = P.filter((pl.col("date") >= first) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
        if sample == "V":
            P = P.filter(pl.col("rt_ok"))
        px = pl.read_parquet(data / "price.parquet"); cohorts = COHORTS
    else:
        P = pl.read_parquet(data / "alts" / f"{coin}_panel_{sample}.parquet"); px = pl.read_parquet(data / "alts" / f"{coin}_price.parquet"); cohorts = COHORTS_ALT
    lp = dict(zip(px["date"].to_list(), np.log(px["close"].to_numpy())))
    dates = P["date"].to_list()
    r = {k: np.array([(lp[d + timedelta(days=k)] - lp[d + timedelta(days=k - 1)]) if (d + timedelta(days=k)) in lp and (d + timedelta(days=k - 1)) in lp else np.nan for d in dates]) for k in LAGS}
    return P, r, cohorts


rows, evrows = [], []
for sample in ("V", "L"):
    for coin in ("btc",) + ASSETS:
        P, r, cohorts = load(coin, sample)
        for c in cohorts:
            x = P[f"rz_d1_{c}"].to_numpy().astype(float); ev = P[f"ev_{c}"].to_numpy().astype(float)
            row = {"sample": sample, "coin": coin, "cohort": c}
            erow = {"sample": sample, "coin": coin, "cohort": c, "events": int((ev != 0).sum())}
            for k in LAGS:
                ok = np.isfinite(x) & np.isfinite(r[k])
                row[f"t_lag{k}"] = nw_slope(x[ok], r[k][ok], 5)[1]
                m = (ev != 0) & np.isfinite(r[k])
                pnl = 1e4 * ev[m] * r[k][m]                    # bps earned by copying the direction on that day
                erow[f"copy_bps_lag{k}"] = float(pnl.mean()); erow[f"t_lag{k}"] = float(pnl.mean() / (pnl.std(ddof=1) / np.sqrt(len(pnl))))
            rows.append(row); evrows.append(erow)
T = pl.DataFrame(rows); E = pl.DataFrame(evrows)
T.write_csv(res / "latency_ladder_tests.csv"); E.write_csv(res / "latency_ladder_events.csv")
print("=== Regression t of the 1-day balance change on the return of day D+lag (25 coin-cohort pairs per sample)")
for sample in ("V", "L"):
    g = T.filter(pl.col("sample") == sample)
    print(f"-- {sample}: " + " | ".join(f"lag {k}: |t|>1.96 in {int((g[f't_lag{k}'].abs() > 1.96).sum())} of {g.height}, mean |t| {g[f't_lag{k}'].abs().mean():.2f}, positive {int((g[f't_lag{k}'] > 0).sum())}" for k in LAGS))
    print(g.select("coin", "cohort", *[f"t_lag{k}" for k in LAGS]))
print("=== Copying big moves: mean bps per event on day D+lag, before costs")
for sample in ("V", "L"):
    g = E.filter(pl.col("sample") == sample)
    print(f"-- {sample}: " + " | ".join(f"lag {k}: mean {g[f'copy_bps_lag{k}'].mean():+.1f} bps, positive in {int((g[f'copy_bps_lag{k}'] > 0).sum())} of {g.height}, |t|>1.96 in {int((g[f't_lag{k}'].abs() > 1.96).sum())}" for k in LAGS))
    print(g.group_by("coin", maintain_order=True).agg(pl.col("events").sum(), *[pl.col(f"copy_bps_lag{k}").mean().alias(f"bps_lag{k}") for k in LAGS]))
# what chance gives for the lag-0 count: shift the signal by 60+ days (same test as elsewhere), V only
cnt = []
packs = []
for coin in ("btc",) + ASSETS:
    P, r, cohorts = load(coin, "V")
    for c in cohorts:
        x = P[f"rz_d1_{c}"].to_numpy().astype(float); ok = np.isfinite(x) & np.isfinite(r[0]); packs.append((x[ok], r[0][ok]))
rng = rng_for("E:ladder", SEED)
for _ in range(500):
    n = 0
    for x, y in packs:
        k = int(rng.integers(60, len(x) - 60)); n += abs(nw_slope(np.roll(x, k), y, 5)[1]) > 1.96
    cnt.append(n)
print("placebo, V, lag 0: |t|>1.96 count over 25 pairs: mean %.1f, 95th pct %d, max %d" % (np.mean(cnt), np.quantile(cnt, 0.95), max(cnt)))
