"""Filter search: state rules at multi-hour horizons. DISCOVERY ONLY (2023-01-01 to 2024-12-31).

A state rule holds a position for W minutes after the last qualifying alert. Reported: time in the market, net PnL a
day, Sharpe, the same for holding Bitcoin throughout, alpha after removing the market's own return, and the circular
day-shift placebo (alerts moved by whole days, wrapping round the period, so time in the market stays the same).
Writes out/d/state_rules.csv and out/d/state_rules.txt.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np

import dsearch as D
import p1_event_study as P
import wa_common as C

lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


def event_sets(rows):
    """name -> (times, signs). Built from alerts before the cut only."""
    S = {}

    def put(name, sel, sign):
        r = [x for x in rows if sel(x)]
        if len(r) >= 40:
            S[name] = (np.array([x["t"] for x in r], np.int64), np.array([sign(x) for x in r], float))

    st = lambda x: x["sym"] in ("USDT", "USDC")
    dirn = lambda x: x["kind"] in ("to_exchange", "from_exchange")
    big = lambda x: float(x["usd"]) >= 1e8
    one = lambda x: 1.0
    put("stable: any exchange alert -> long", lambda x: st(x) and dirn(x), one)
    put("stable: any exchange alert >=100M -> long", lambda x: st(x) and dirn(x) and big(x), one)
    put("stable: to exchange -> long", lambda x: st(x) and x["kind"] == "to_exchange", one)
    put("stable: to exchange >=100M -> long", lambda x: st(x) and x["kind"] == "to_exchange" and big(x), one)
    put("stable: from exchange -> long", lambda x: st(x) and x["kind"] == "from_exchange", one)
    put("stable: from exchange >=100M -> long", lambda x: st(x) and x["kind"] == "from_exchange" and big(x), one)
    put("stable: signed (to = long, from = short)", lambda x: st(x) and dirn(x), lambda x: 1.0 if x["kind"] == "to_exchange" else -1.0)
    put("stable: signed >=100M", lambda x: st(x) and dirn(x) and big(x), lambda x: 1.0 if x["kind"] == "to_exchange" else -1.0)
    put("stable: Tether Treasury on either side -> long", lambda x: st(x) and "tether treasury" in (x["src"], x["dst"]), one)
    put("stable: USDT exchange alert -> long", lambda x: x["sym"] == "USDT" and dirn(x), one)
    put("stable: USDC exchange alert -> long", lambda x: x["sym"] == "USDC" and dirn(x), one)
    put("stable: no exchange involved -> long", lambda x: st(x) and x["kind"] == "unlabelled", one)
    put("BTC: any exchange alert -> long", lambda x: x["sym"] == "BTC" and dirn(x), one)
    put("BTC: any exchange alert >=100M -> long", lambda x: x["sym"] == "BTC" and dirn(x) and big(x), one)
    put("BTC: copy (to = short, from = long)", lambda x: x["sym"] == "BTC" and dirn(x), lambda x: -1.0 if x["kind"] == "to_exchange" else 1.0)
    put("BTC: deposits -> short", lambda x: x["sym"] == "BTC" and x["kind"] == "to_exchange", lambda x: -1.0)
    put("BTC: withdrawals -> long", lambda x: x["sym"] == "BTC" and x["kind"] == "from_exchange", one)
    put("ETH: any exchange alert -> long", lambda x: x["sym"] == "ETH" and dirn(x), one)
    put("any coin: any alert >=100M -> long", big, one)
    return S


def main():
    os.makedirs(os.path.join(C.OUT, "d"), exist_ok=True)
    rows = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            r["t"] = int(C.parse_utc(r["utc"]).timestamp())
            if r["t"] < P.SPLIT:                                   # discovery only
                rows.append(r)
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    i0, i1 = int(M.idx(C.START.timestamp() // 60)), int(M.idx(P.SPLIT // 60))
    S = event_sets(rows)
    out = []
    say(f"discovery period: {(i1 - i0) // 1440} days; holding Bitcoin throughout: {1e-2 * 1e4 * (M.lo[i1] - M.lo[i0]):+.0f}% (log), "
        f"Sharpe {D.sharpe(np.diff(M.lo[i0:i1 + 1:1440]) * 1e4):.2f}")
    say(f"{'rule':<50s} {'hold':>6s} {'alerts':>6s} {'in mkt':>6s} {'net/day':>8s} {'Sharpe':>7s} {'alpha/d':>8s} {'t':>6s} {'beta':>5s} {'p(net)':>7s} {'p(alpha)':>8s} {'2023':>7s} {'2024':>7s}")
    for name, (t, sg) in S.items():
        e = M.idx(t // 60) + 1
        for W in (240, 1440, 2880):
            o = D.state_report(M, e, sg, W, i0, i1)
            net, _, mkt, _, _ = D.state_daily(M, e, sg, W, i0, i1)
            o["net_2023"], o["net_2024"] = float(net[:365].mean()), float(net[365:].mean())
            out.append({"rule": name, "W": W, "alerts": len(t), **o})
            say(f"{name:<50s} {W:>5d}m {len(t):>6d} {o['in_market']:>6.2f} {o['net_bps_day']:>+8.2f} {o['sharpe_net']:>+7.2f} {o['alpha_bps_day']:>+8.2f} {o['alpha_t']:>+6.2f} "
                f"{o['beta']:>5.2f} {o['placebo_p_net']:>7.3f} {o['placebo_p_alpha']:>8.3f} {o['net_2023']:>+7.2f} {o['net_2024']:>+7.2f}")
    with open(os.path.join(C.OUT, "d", "state_rules.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    with open(os.path.join(C.OUT, "d", "state_rules.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
