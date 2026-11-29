"""The rules of the filter search as code: one definition, used by the discovery checks and by the evaluation.

Every signal uses only alerts posted earlier and prices before the entry. Nothing here computes a forward return.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np

import d6_stable_variants as V
import wa_common as C


def stable_signals(M):
    """Stablecoin exchange alerts (USDT, USDC; exactly one side is an exchange): entry minute, USD, trailing-90-day rank;
    and the hourly surge series (epoch hour, entry minute, percentile of the last 24h of alert USD in the trailing 90 days)."""
    rows = V.stable_stream()
    t = np.array([r[0] for r in rows], np.int64)
    usd = np.array([r[1] for r in rows])
    rank = V.trailing_rank(t, usd)
    h0, h1 = int(C.START.timestamp() // 3600), int((M.start_ms // 1000 + M.n * 60) // 3600)
    hours, s24, pct = V.surge_hours(t, usd, h0, h1)
    return {"t": t, "usd": usd, "rank": rank, "entry": M.idx(t // 60) + 1, "hours": hours, "hour_entry": M.idx(hours * 60), "surge_pct": pct}


def btc_features():
    """The feature table of d1_features.py for directional Bitcoin alerts, as arrays."""
    with gzip.open(os.path.join(C.OUT, "d", "features.csv.gz"), "rt", newline="") as f:
        R = [r for r in csv.DictReader(f) if int(r["dir"]) != 0]
    num = lambda k: np.array([float(r[k]) if r[k] not in ("", None) else np.nan for r in R])
    F = {k: num(k) for k in R[0] if k not in ("kind", "src", "dst", "venue", "other_kind", "other_name")}
    F["t"] = F["t"].astype(np.int64)
    F["venue"] = np.array([C.entity_key(r["venue"]) for r in R])
    return F


def locked_rules(M):
    """name -> dict(kind='state'|'event', entry, sign, hold, t). The five rules of LOCKED.md; see that file for the words."""
    S = stable_signals(M)
    out = {}
    m = S["rank"] >= 0.90
    out["S1 stablecoin alert in the top 10% by size -> long 24h"] = {"kind": "state", "entry": S["entry"][m], "sign": np.ones(int(m.sum())), "hold": 1440, "t": S["t"][m]}
    m = S["rank"] >= 0.75
    out["S2 stablecoin alert in the top 25% by size -> long 24h"] = {"kind": "state", "entry": S["entry"][m], "sign": np.ones(int(m.sum())), "hold": 1440, "t": S["t"][m]}
    F = btc_features()
    clean = (F["has_tx"] == 1) & (F["internal_any"] == 0) & (F["dir"] < 0)
    e = M.idx(F["t"] // 60) + 1
    m = clean & (F["size_pct"] >= 0.9)
    out["B1 real deposit in the top 10% by size -> short 60 min"] = {"kind": "event", "entry": e[m], "sign": -np.ones(int(m.sum())), "hold": 60, "t": F["t"][m]}
    m = clean & (-F["pre60_bps"] <= -20)                         # the copy direction is short, so "against" = Bitcoin rose 20 bps or more
    out["B2 real deposit after Bitcoin rose 20 bps in the hour -> short 60 min"] = {"kind": "event", "entry": e[m], "sign": -np.ones(int(m.sum())), "hold": 60, "t": F["t"][m]}
    m = (F["has_tx"] == 1) & (F["dir"] < 0) & (F["age_days"] >= 155)
    out["B3 deposit of coins unmoved for 155 days or more -> short 5 min"] = {"kind": "event", "entry": e[m], "sign": -np.ones(int(m.sum())), "hold": 5, "t": F["t"][m]}
    return out
