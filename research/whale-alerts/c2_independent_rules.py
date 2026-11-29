"""Independent recomputation of the locked rules with pandas, written separately from rules.py / dsearch.py.

Default: the discovery period. With WA_EVAL=1 (after the lock): the evaluation period. Prints its own numbers next to
those of e1_evaluate.py (out/e/*.json) and says whether they agree.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

import wa_common as C

EXCH_COST = 7.0          # bps a side
SPLIT = pd.Timestamp("2025-01-01", tz="UTC")
START = pd.Timestamp("2023-01-01", tz="UTC")


def minutes():
    start_ms, opens = C.load_minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    idx = pd.date_range(pd.Timestamp(start_ms, unit="ms", tz="UTC"), periods=len(opens), freq="min")
    return pd.Series(np.asarray(opens, float), index=idx)


def stable_alerts():
    a = pd.read_csv(os.path.join(C.OUT, "s1", "alerts.csv.gz"))
    a = a[a["sym"].isin(["USDT", "USDC"]) & a["kind"].isin(["to_exchange", "from_exchange"])].copy()
    a["ts"] = pd.to_datetime(a["utc"], utc=True)
    a = a.sort_values(["ts", "usd", "kind"], ascending=[True, True, False]).reset_index(drop=True)
    return a


def rank_90d(a):
    out = []
    ts = a["ts"].values.astype("datetime64[s]").astype(np.int64)
    usd = a["usd"].values
    for i in range(len(a)):
        m = (ts < ts[i]) & (ts >= ts[i] - 90 * 86400)
        out.append(np.nan if m.sum() < 20 else float((usd[m] <= usd[i]).mean()))
    return np.array(out)


def state_rule(px, signal_times, hold_min, lo, hi):
    """Long from the first whole minute after each signal until hold_min minutes after the last one. Daily net bps."""
    win = px[(px.index >= lo) & (px.index <= hi)]
    pos = pd.Series(0.0, index=win.index[:-1])
    for ts in signal_times:
        a = ts.floor("min") + pd.Timedelta(minutes=1)
        b = a + pd.Timedelta(minutes=hold_min)
        if b <= lo or a >= hi:
            continue
        pos.loc[max(a, lo):b - pd.Timedelta(minutes=1)] = 1.0
    r = np.log(win).diff().shift(-1).iloc[:-1] * 1e4
    turns = pos.diff().abs()
    turns.iloc[0] = pos.iloc[0]
    cost = turns * EXCH_COST
    cost.iloc[-1] += pos.iloc[-1] * EXCH_COST
    net = (pos * r - cost).groupby(pos.index.floor("D")).sum()
    return net, float(pos.mean())


def event_rule(px, times, hold_min, lo, hi):
    out = []
    for ts in times:
        a = ts.floor("min") + pd.Timedelta(minutes=1)
        b = a + pd.Timedelta(minutes=hold_min)
        if a < lo or b >= hi:
            continue
        out.append(-1e4 * np.log(px.loc[b] / px.loc[a]))               # short
    return np.array(out)


def main():
    evaluation = os.environ.get("WA_EVAL") == "1"
    px = minutes()
    if evaluation:
        lo = SPLIT
        days = (px.index[-1] - lo).days
        hi = lo + pd.Timedelta(days=days)
        ref = json.load(open(os.path.join(C.OUT, "e", "evaluation.json")))
    else:
        lo, hi = START, SPLIT
        ref = json.load(open(os.path.join(C.OUT, "e", "discovery_check.json")))
    a = stable_alerts()
    a["rank"] = rank_90d(a)
    ok = True

    def compare(name, mine, theirs, tol):
        nonlocal ok
        good = abs(mine - theirs) <= tol
        ok &= good
        print(f"   {name:<28s} here {mine:+10.3f}   e1_evaluate {theirs:+10.3f}   {'agree' if good else 'DIFFER'}")

    for key, r in ref["rules"].items():
        print(key)
        if key.startswith("S"):
            sig = a.loc[a["rank"] >= (0.90 if key.startswith("S1") else 0.75), "ts"]
            net, share = state_rule(px, list(sig), 1440, lo, hi)
            compare("net bps a day", float(net.mean()), r["net_bps_day"], 0.05)
            compare("share of time in the market", share, r["in_market"], 0.002)
            compare("Sharpe", float(net.mean() / net.std(ddof=1) * np.sqrt(365)), r["sharpe_net"], 0.02)
        elif key.startswith("B"):
            f = pd.read_csv(os.path.join(C.OUT, "d", "features.csv.gz"))
            f = f[(f["dir"] == -1) & (f["has_tx"] == 1)]
            if key.startswith("B3"):
                f, hold = f[f["age_days"] >= 155], 5
            else:
                f, hold = f[f["internal_any"] == 0], 60
                f = f[f["size_pct"] >= 0.9] if key.startswith("B1") else f[f["pre60_bps"] >= 20]
            y = event_rule(px, list(pd.to_datetime(f["t"], unit="s", utc=True)), hold, lo, hi)
            compare("trades", float(len(y)), float(r["n"]), 0.5)
            compare("gross bps a trade", float(y.mean()), r["gross_bps"], 0.02)
        else:
            print("   (not recomputed here)")
    print("ALL AGREE" if ok else "DIFFERENCES FOUND")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
