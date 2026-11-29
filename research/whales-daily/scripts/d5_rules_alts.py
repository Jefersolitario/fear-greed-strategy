"""Pre-registered copy rules for the altcoin extension: per asset and the four-asset portfolio.
usage: python -I d5_rules_alts.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import SEED, HORIZONS, N_PLACEBO, COST, NOTIONAL
from config_alts import *
from stats import sharpe, max_drawdown, rng_for

data, res = Path(sys.argv[1]), Path(sys.argv[2])
alts = data / "alts"


def target_from_events(ev, H):
    tp = np.zeros(len(ev)); last_dir, age = 0, 10 ** 9
    for i, e in enumerate(ev):
        if e != 0:
            last_dir, age = e, 0
        else:
            age += 1
        tp[i] = last_dir if age < H else 0
    return tp


def book(h, r, cost):
    """Daily PnL in USD for positions h held during each day, returns r, costs charged on the day of the trade."""
    nxt = np.concatenate([h[1:], [0.0]])
    tc = cost * np.abs(nxt - h); tc[0] += cost * abs(h[0])
    return NOTIONAL * (h * r - tc), tc


def stats_of(pnl, n_assets=1):
    return {"pnl_usd": float(pnl.sum()), "ann_return_pct": float(100 * pnl.mean() * 365 / (NOTIONAL * n_assets)), "sharpe": sharpe(pnl), "max_dd_usd": max_drawdown(pnl)}


def series_for(a, sample):
    """Calendar-complete event series (0 where nothing was published) and the daily return, aligned so that
    held[i] is the position during day cal[i]+2, decided from the state of day cal[i]."""
    P = pl.read_parquet(alts / f"{a}_panel_{sample}.parquet")
    px = pl.read_parquet(alts / f"{a}_price.parquet"); pdict = dict(zip(px["date"].to_list(), px["close"].to_numpy()))
    first = V_FIRST if sample == "V" else P.filter(pl.col("rz_d7_p01").is_not_nan() & pl.col("rz_d7_p01").is_not_null())["date"].min()
    first = max(first, px["date"].min())
    cal = [first + timedelta(days=i) for i in range((LAST - first).days + 1)]
    pos = {d: i for i, d in enumerate(cal)}
    ev = {c: np.zeros(len(cal)) for c in COHORTS_ALT}
    for row in P.select("date", *[f"ev_{c}" for c in COHORTS_ALT]).iter_rows(named=True):
        i = pos.get(row["date"])
        if i is not None:
            for c in COHORTS_ALT:
                ev[c][i] = row[f"ev_{c}"]
    ret = np.array([pdict[d + timedelta(days=2)] / pdict[d + timedelta(days=1)] - 1 for d in cal])
    return cal, ev, ret


rows = []
store = {}
for sample in ("V", "L"):
    for a in ASSETS:
        cal, ev, ret = series_for(a, sample)
        bh_pnl = NOTIONAL * ret
        for c in COHORTS_ALT:
            for H in HORIZONS:
                tp = target_from_events(ev[c], H)
                for mode in ("long_short", "long_flat"):
                    h = tp if mode == "long_short" else np.maximum(tp, 0.0)
                    pnl, tc = book(h, ret, COST)
                    name = f"C:{sample}:{a}:{c}:H{H}:{mode}"
                    rng = rng_for(name, SEED); n = len(h)
                    ks = rng.integers(30, n - 30, size=N_PLACEBO)
                    sh = np.array([sharpe(NOTIONAL * (np.roll(h, k) * ret - np.roll(tc, k))) for k in ks])
                    rows.append({"sample": sample, "asset": a, "cohort": c, "H": H, "mode": mode, "first_day": str(cal[0] + timedelta(days=2)), "days": n, **stats_of(pnl),
                                 "days_long_pct": float(100 * (h > 0).mean()), "days_short_pct": float(100 * (h < 0).mean()),
                                 "trades": int(np.sum(np.abs(np.diff(np.concatenate([[0.0], h, [0.0]]))) > 0)), "gross_pnl_usd": float(NOTIONAL * (h * ret).sum()),
                                 "placebo_p_sharpe": float((1 + np.sum(sh >= sharpe(pnl))) / (N_PLACEBO + 1)), "placebo_median_sharpe": float(np.median(sh)),
                                 "bh_sharpe": sharpe(bh_pnl), "bh_ann_return_pct": float(100 * bh_pnl.mean() * 365 / NOTIONAL), "bh_max_dd_usd": max_drawdown(bh_pnl)})
                    if sample == "V":
                        store[(a, c, H, mode)] = (h, ret)
pl.DataFrame(rows).write_csv(res / "alts_rules.csv")

# ---------- the four-asset portfolio, sample V ----------
prow, curves = [], []
n = len(store[(ASSETS[0], "p01", 1, "long_short")][0])
calV = [V_FIRST + timedelta(days=i + 2) for i in range(n)]
bh_port = sum(NOTIONAL * store[(a, "p01", 1, "long_short")][1] for a in ASSETS)
for c in COHORTS_ALT:
    for H in HORIZONS:
        for mode in ("long_short", "long_flat"):
            hs = [store[(a, c, H, mode)][0] for a in ASSETS]; rs = [store[(a, c, H, mode)][1] for a in ASSETS]
            out = {"cohort": c, "H": H, "mode": mode, "days": n}
            for cost, tag in ((COST, ""), (2 * COST, "_20bps")):
                books = [book(h, r, cost) for h, r in zip(hs, rs)]
                pnl = sum(b[0] for b in books)
                out |= {k + tag: v for k, v in stats_of(pnl, len(ASSETS)).items()}
                if tag == "":
                    rng = rng_for(f"C:portfolio:{c}:H{H}:{mode}", SEED)
                    ks = rng.integers(30, n - 30, size=N_PLACEBO)
                    sh = np.array([sharpe(sum(NOTIONAL * (np.roll(h, k) * r - np.roll(b[1], k)) for h, r, b in zip(hs, rs, books))) for k in ks])
                    out |= {"placebo_p_sharpe": float((1 + np.sum(sh >= sharpe(pnl))) / (N_PLACEBO + 1)), "placebo_median_sharpe": float(np.median(sh)),
                            "avg_gross_exposure_pct": float(100 * np.mean(sum(np.abs(h) for h in hs)) / len(ASSETS)), "avg_net_exposure_pct": float(100 * np.mean(sum(hs)) / len(ASSETS)),
                            "trades": int(sum(np.sum(np.abs(np.diff(np.concatenate([[0.0], h, [0.0]]))) > 0) for h in hs)),
                            "assets_with_positive_sharpe": int(sum(sharpe(b[0]) > 0 for b in books))}
                    curves.append(pl.DataFrame({"date": calV, "pnl": pnl}).with_columns(rule=pl.lit(f"{c}:H{H}:{mode}")))
            out |= {"bh_sharpe": sharpe(bh_port), "bh_ann_return_pct": float(100 * bh_port.mean() * 365 / (NOTIONAL * len(ASSETS))), "bh_max_dd_usd": max_drawdown(bh_port)}
            prow.append(out)
pl.DataFrame(prow).write_csv(res / "alts_portfolio_rules.csv")
pl.concat(curves).write_parquet(res / "alts_portfolio_curves.parquet")
print("wrote alts_rules.csv", len(rows), "rules; alts_portfolio_rules.csv", len(prow))
