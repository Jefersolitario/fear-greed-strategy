"""Pre-registered copy rules for families A and B.
usage: python -I b3_rules.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import *
from stats import sharpe, max_drawdown, rng_for

data, res = Path(sys.argv[1]), Path(sys.argv[2]); res.mkdir(parents=True, exist_ok=True)
price = pl.read_parquet(data / "price.parquet").select("date", "close").sort("date")
A = pl.read_parquet(data / "panel_A.parquet").sort("date")
B = pl.read_parquet(data / "panel_B.parquet").sort("date")
pdates = price["date"].to_list()
pidx = {d: i for i, d in enumerate(pdates)}
close = price["close"].to_numpy()
ret = np.full(len(close), np.nan); ret[1:] = close[1:] / close[:-1] - 1          # simple return of calendar day t


def target_from_events(ev, H):
    """Direction of the most recent event among the last H signal days (0 if none)."""
    tp = np.zeros(len(ev))
    last_dir, age = 0, 10 ** 9
    for i, e in enumerate(ev):
        if e != 0:
            last_dir, age = e, 0
        else:
            age += 1
        tp[i] = last_dir if age < H else 0
    return tp


def run_rule(sig_dates, target, first_sig, last_sig, name):
    """target[i] is decided from the state of signal day D=sig_dates[i]; it is held during calendar day D+2
    (from the close of D+1 to the close of D+2). Costs are charged on the day of the trade."""
    held = np.zeros(len(close))
    in_sample = np.zeros(len(close), bool)
    for d, tp in zip(sig_dates, target):
        if d < first_sig or d > last_sig:
            continue
        j = pidx.get(d + timedelta(days=2))
        if j is not None:
            held[j] = tp; in_sample[j] = True
    idx = np.where(in_sample)[0]
    lo, hi = idx[0], idx[-1]
    h = held[lo: hi + 1]; r = ret[lo: hi + 1]
    nxt = np.concatenate([h[1:], [0.0]])                       # the book is closed after the last day
    prev = np.concatenate([[0.0], h[:-1]])
    trade_cost = COST * np.abs(nxt - h)
    trade_cost[0] += COST * abs(h[0] - 0.0)                    # opening trade
    pnl = NOTIONAL * (h * r - trade_cost)
    bh_pnl = NOTIONAL * r
    out = {"rule": name, "first_day": str(pdates[lo]), "last_day": str(pdates[hi]), "days": int(len(h)),
           "pnl_usd": float(pnl.sum()), "ann_return_pct": float(100 * pnl.mean() * 365 / NOTIONAL), "sharpe": sharpe(pnl),
           "max_dd_usd": max_drawdown(pnl), "days_long_pct": float(100 * (h > 0).mean()), "days_short_pct": float(100 * (h < 0).mean()),
           "trades": int(np.sum(np.abs(np.diff(np.concatenate([[0.0], h, [0.0]]))) > 0)),
           "gross_pnl_usd": float(NOTIONAL * (h * r).sum()),
           "bh_ann_return_pct": float(100 * bh_pnl.mean() * 365 / NOTIONAL), "bh_sharpe": sharpe(bh_pnl), "bh_max_dd_usd": max_drawdown(bh_pnl)}
    # placebo: circular shifts of the held series against the same returns
    rng = rng_for(name, SEED)
    n = len(h)
    ks = rng.integers(30, n - 30, size=N_PLACEBO)
    sh = np.empty(N_PLACEBO)
    for i, k in enumerate(ks):
        pk = NOTIONAL * (np.roll(h, k) * r - np.roll(trade_cost, k))   # same trades, same costs, shifted in time
        sh[i] = sharpe(pk)
    out["placebo_p_sharpe"] = float((1 + np.sum(sh >= out["sharpe"])) / (N_PLACEBO + 1))
    out["placebo_median_sharpe"] = float(np.median(sh))
    return out, pl.DataFrame({"date": pdates[lo: hi + 1], "held": h, "ret": r, "pnl": pnl, "bh_pnl": bh_pnl})


rows, curves = [], {}
sdA = A["date"].to_list()
for sample, first, need_rt in (("V", V_FIRST_SIGNAL_DAY, True), ("L", L_FIRST_SIGNAL_DAY, False)):
    for c in COHORTS:
        ev = A[f"ev_{c}"].to_numpy().astype(float)
        if need_rt:
            ev = np.where(A["rt_ok"].to_numpy(), ev, 0.0)      # a state not yet published cannot trigger a trade
        for H in HORIZONS:
            tp = target_from_events(ev, H)
            for mode in ("long_short", "long_flat"):
                t = tp if mode == "long_short" else np.maximum(tp, 0.0)
                name = f"A:{sample}:{c}:H{H}:{mode}"
                o, curve = run_rule(sdA, t, first, A_LAST_SIGNAL_DAY, name)
                rows.append(o | {"family": "A", "sample": sample, "cohort": c, "H": H, "mode": mode})
                curves[name] = curve
sdB = B["date"].to_list()
evB = B["ev"].to_numpy().astype(float)
for H in HORIZONS:
    out_mask = target_from_events(evB, H)                      # 1 for H days after an event
    for mode, t in (("long_except_flat", 1.0 - out_mask), ("short_after_event", -out_mask)):
        name = f"B:L:spent365:H{H}:{mode}"
        o, curve = run_rule(sdB, t, L_FIRST_SIGNAL_DAY, sdB[-1], name)
        rows.append(o | {"family": "B", "sample": "L", "cohort": "spent365", "H": H, "mode": mode})
        curves[name] = curve
df = pl.DataFrame(rows)
df.write_csv(res / "rules.csv")
pl.concat([v.with_columns(rule=pl.lit(k)) for k, v in curves.items()]).write_parquet(res / "rule_curves.parquet")
print("wrote", res / "rules.csv", df.height, "rules")
