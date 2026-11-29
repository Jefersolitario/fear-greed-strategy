"""Filter search, step 2: DISCOVERY ONLY. Every alert from 2025-01-01 on is dropped before any return is joined.

Tries every atom (one feature condition), alone and combined with "not internal", on each side, clock and hold,
and compares the best cells with what the best of the same family reaches when all alerts are moved by whole days.
Writes out/d/discovery_cells.csv and out/d/discovery.txt.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np

import p1_event_study as P
import wa_common as C

HOLDS = (5, 15, 60, 240)
MIN_N = 80
RETAIL = {"binance", "okex", "okx", "bybit", "kraken", "bitfinex", "bitstamp", "kucoin", "huobi", "htx", "gateio", "gate", "bitget", "mexc",
          "cryptocom", "upbit", "bithumb", "bitflyer", "binanceus", "bittrex", "bitmex", "coincheck", "deribit", "poloniex"}
lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


def num(col, default=np.nan):
    return np.array([float(v) if v not in ("", None) else default for v in col])


def load():
    with gzip.open(os.path.join(C.OUT, "d", "features.csv.gz"), "rt", newline="") as f:
        rows = [r for r in csv.DictReader(f) if int(r["t"]) < P.SPLIT and int(r["dir"]) != 0]      # discovery only
    return rows


def main():
    R = load()
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    cut = int(M.idx(P.SPLIT // 60))                       # no price from 2025 on is read either
    n = len(R)
    t = num([r["t"] for r in R]).astype(np.int64)
    d = num([r["dir"] for r in R])
    day = t // 86400
    year = np.array([int(r["year"]) for r in R])
    F = {k: num([r[k] for r in R]) for k in ("usd", "size_pct", "gap_prev_s", "n_prev60", "rep_lot", "netflow60_musd", "netflow240_musd", "pre10_bps", "pre60_bps",
                                              "pre240_bps", "absvol60_bps", "bt", "fs", "ni", "no", "nia", "noa", "age_days", "share_back_to_sender", "alert_share_of_tx",
                                              "fee_sat_vb", "delay_s", "link_same", "link_other_exchange", "round_trip", "repeat_counterparty", "sweep", "batch",
                                              "returns_to_sender", "internal_any", "has_tx", "new_wallet", "hour", "weekday", "dest_found")}
    venue = np.array([C.entity_key(r["venue"]) for r in R])
    other_kind = np.array([r["other_kind"] for r in R])
    has_chain = bool(np.nansum(F["has_tx"]) > 0)
    say(f"discovery sample: {n} directional alerts before 2025-01-01 ({int((d < 0).sum())} deposits, {int((d > 0).sum())} withdrawals); chain data: {has_chain}")

    def entry_for(clock):
        if clock == "alert":
            return M.idx(t // 60) + 1
        src = F["bt"] if clock == "block" else F["fs"]
        e = np.full(n, -10 ** 9, np.int64)
        ok = np.isfinite(src)
        e[ok] = M.idx(src[ok].astype(np.int64) // 60) + 1
        return e

    clocks = ["alert"] + (["block"] if has_chain else []) + (["firstseen"] if np.isfinite(F["fs"]).sum() > 500 else [])
    RET = {}
    for c in clocks:
        e = entry_for(c)
        for H in HOLDS:
            y = d * M.ret(e, e + H)
            y[(e + H >= cut) | (e < 0)] = np.nan
            RET[(c, H)] = y

    def stat(mask, clock, H):
        y = RET[(clock, H)][mask]
        ok = np.isfinite(y)
        if ok.sum() < 5:
            return None
        return {"n": int(ok.sum()), "mean": float(np.mean(y[ok])), "t": P.day_t(y, day[mask]),
                "mean_2023": float(np.nanmean(y[year[mask] == 2023])) if (year[mask] == 2023).any() else float("nan"),
                "mean_2024": float(np.nanmean(y[year[mask] == 2024])) if (year[mask] == 2024).any() else float("nan")}

    # ---- atoms ----
    q = lambda x, p: np.nanquantile(x, p)
    aligned60 = d * F["pre60_bps"]
    flow60 = -d * F["netflow60_musd"]                    # positive: the hour's net flow points the same way as this alert
    atoms = {"all": np.ones(n, bool),
             "venue: retail spot exchanges": np.isin(venue, list(RETAIL)),
             "venue: coinbase": venue == "coinbase", "venue: coinbase institutional": venue == "coinbaseinstitutional",
             "venue: not coinbase institutional": venue != "coinbaseinstitutional",
             "venue: binance": venue == "binance", "venue: kraken": venue == "kraken", "venue: bitfinex": venue == "bitfinex",
             "counterparty: named (fund, miner, market maker)": other_kind == "other", "counterparty: unknown wallet": other_kind == "unknown",
             "counterparty: new wallet": F["new_wallet"] == 1,
             "size: top third (90-day rank)": F["size_pct"] >= 2 / 3, "size: top tenth": F["size_pct"] >= 0.9, "size: bottom third": F["size_pct"] <= 1 / 3,
             "size: 200M USD or more": F["usd"] >= 2e8, "size: 500M USD or more": F["usd"] >= 5e8,
             "hours: 00-07 UTC": F["hour"] < 7, "hours: 07-13 UTC": (F["hour"] >= 7) & (F["hour"] < 13), "hours: 13-21 UTC": (F["hour"] >= 13) & (F["hour"] < 21),
             "hours: 21-24 UTC": F["hour"] >= 21, "weekend": F["weekday"] >= 5,
             "first after 6 quiet hours": F["gap_prev_s"] >= 6 * 3600, "first after 1 quiet hour": F["gap_prev_s"] >= 3600,
             "burst: 3 or more alerts in the last hour": F["n_prev60"] >= 3,
             "market moved the copy way in the last hour (20 bps)": aligned60 >= 20, "market moved against in the last hour (20 bps)": aligned60 <= -20,
             "market flat in the last hour": np.abs(aligned60) < 20,
             "busy hour (top third of activity)": F["absvol60_bps"] >= q(F["absvol60_bps"], 2 / 3), "calm hour (bottom third)": F["absvol60_bps"] <= q(F["absvol60_bps"], 1 / 3),
             "hour's net flow agrees, 200M or more": flow60 >= 200, "hour's net flow agrees, 500M or more": flow60 >= 500,
             "hour's net flow disagrees": flow60 < 0,
             "not a repeated lot": F["rep_lot"] == 0, "repeated lot": F["rep_lot"] == 1}
    if has_chain:
        tx = F["has_tx"] == 1
        atoms |= {"chain: not internal (any flag)": tx & (F["internal_any"] == 0), "chain: internal (any flag)": tx & (F["internal_any"] == 1),
                  "chain: linked to the same exchange": F["link_same"] == 1, "chain: coins came from / went to this exchange before": F["round_trip"] == 1,
                  "chain: repeat counterparty address": F["repeat_counterparty"] == 1, "chain: never seen counterparty": tx & (F["repeat_counterparty"] == 0) & (F["round_trip"] == 0) & (F["link_same"] == 0),
                  "chain: sweep or batch": (F["sweep"] == 1) | (F["batch"] == 1), "chain: one input address": F["nia"] == 1, "chain: 1-2 outputs": F["no"] <= 2,
                  "chain: alert is 90%+ of the transaction": F["alert_share_of_tx"] >= 0.9,
                  "chain: coins older than 1 year": F["age_days"] >= 365, "chain: coins older than 155 days": F["age_days"] >= 155,
                  "chain: coins 30-155 days": (F["age_days"] >= 30) & (F["age_days"] < 155), "chain: coins younger than 30 days": F["age_days"] < 30,
                  "chain: coins younger than 1 day": F["age_days"] < 1,
                  "chain: alert within 2 min of the block": F["delay_s"] <= 120, "chain: high fee (top third)": F["fee_sat_vb"] >= q(F["fee_sat_vb"], 2 / 3)}
    sides = {"deposits (short)": d < 0, "withdrawals (long)": d > 0, "both sides": np.ones(n, bool)}
    base = {"": np.ones(n, bool)}
    if has_chain:
        base["not internal & "] = (F["has_tx"] == 1) & (F["internal_any"] == 0)

    cells = []
    masks = {}
    for sname, sm in sides.items():
        for bname, bm in base.items():
            for aname, am in atoms.items():
                if bname and aname.startswith("chain: not internal") or (bname and aname.startswith("chain: internal")):
                    continue
                m = sm & bm & np.nan_to_num(am.astype(float), nan=0.0).astype(bool)
                if m.sum() < MIN_N:
                    continue
                key = f"{sname} | {bname}{aname}"
                masks[key] = m
                for c in clocks:
                    for H in HOLDS:
                        s = stat(m, c, H)
                        if s and s["n"] >= MIN_N:
                            cells.append({"cell": key, "clock": c, "H": H, **s})
    say(f"cells tried: {len(cells)} ({len(masks)} subsets x {len(clocks)} clocks x {len(HOLDS)} holds), each with at least {MIN_N} alerts")
    with open(os.path.join(C.OUT, "d", "discovery_cells.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cells[0]))
        w.writeheader()
        w.writerows(cells)

    # ---- what does the best of this family look like under the placebo? ----
    def family_placebo(cells_, label):
        obs_t = np.array([c["t"] for c in cells_]); obs_m = np.array([c["mean"] for c in cells_])
        mx_t, mn_t, mx_m = [], [], []
        for k in P.SHIFTS:
            ts, ms_ = [], []
            for c in cells_:
                m = masks[c["cell"]]
                e = entry_for(c["clock"])[m] + k * 1440
                y = d[m] * M.ret(e, e + c["H"])
                y[(e + c["H"] >= cut) | (e < 0)] = np.nan
                if np.isfinite(y).sum() >= MIN_N // 2:
                    ts.append(P.day_t(y, day[m] + k)); ms_.append(np.nanmean(y))
            if ts:
                mx_t.append(np.nanmax(ts)); mn_t.append(np.nanmin(ts)); mx_m.append(np.nanmax(ms_))
        mx_t, mn_t, mx_m = np.array(mx_t), np.array(mn_t), np.array(mx_m)
        say(f"{label}: best observed t {np.nanmax(obs_t):+.2f} (placebo best-of-family: median {np.median(mx_t):+.2f}, 95th pct {np.quantile(mx_t, 0.95):+.2f}; share of shifts at least as high {np.mean(mx_t >= np.nanmax(obs_t)):.2f})")
        say(f"{label}: worst observed t {np.nanmin(obs_t):+.2f} (placebo worst-of-family: median {np.median(mn_t):+.2f}, 5th pct {np.quantile(mn_t, 0.05):+.2f}; share of shifts at least as low {np.mean(mn_t <= np.nanmin(obs_t)):.2f})")
        say(f"{label}: best observed mean {np.nanmax(obs_m):+.1f} bps (placebo best-of-family mean: median {np.median(mx_m):+.1f}, 95th pct {np.quantile(mx_m, 0.95):+.1f})")

    say("\n=== Best-of-family check (day-shift placebo, discovery period)")
    family_placebo(cells, "all cells")

    def show(title, sel, k=25):
        say(f"\n=== {title}")
        say(f"{'cell':<92s} {'clock':<9s} {'hold':>5s} {'n':>5s} {'mean':>7s} {'net':>7s} {'t':>6s} {'2023':>7s} {'2024':>7s}")
        for c in sel[:k]:
            say(f"{c['cell'][:92]:<92s} {c['clock']:<9s} {c['H']:>4d}m {c['n']:>5d} {c['mean']:>+7.2f} {c['mean'] - C.ROUND_TRIP_BPS:>+7.2f} {c['t']:>+6.2f} {c['mean_2023']:>+7.2f} {c['mean_2024']:>+7.2f}")

    ok = [c for c in cells if np.isfinite(c["t"])]
    show("Top 25 by t (copy direction)", sorted(ok, key=lambda c: -c["t"]))
    show("Top 25 by mean gross return (bps)", sorted(ok, key=lambda c: -c["mean"]))
    show("Bottom 15 by t (fade direction)", sorted(ok, key=lambda c: c["t"]), 15)
    pos = [c for c in ok if c["mean"] > C.ROUND_TRIP_BPS]
    say(f"\ncells whose gross mean beats the 14 bps cost: {len(pos)} of {len(ok)}; of those with t >= 2.5 and the same sign in 2023 and 2024: "
        f"{sum(1 for c in pos if c['t'] >= 2.5 and c['mean_2023'] > 0 and c['mean_2024'] > 0)}")
    show("Cells with a gross mean above the cost, by t", sorted(pos, key=lambda c: -c["t"]), 30)
    for sname in sides:
        show(f"Every atom, {sname}, alert clock, 15 and 60 minutes", sorted([c for c in ok if c["cell"].startswith(sname) and c["clock"] == "alert" and c["H"] in (15, 60) and " | not internal & " not in c["cell"]],
                                                                         key=lambda c: (c["cell"], c["H"])), 200)
    with open(os.path.join(C.OUT, "d", "discovery.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
