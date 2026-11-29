"""Description after the evaluation (29 Nov 2026). NOT a test and not a source of new rules: the five locked rules
have been evaluated and all failed. This only shows, period by period, the three things the search was asked about:
what removing same-entity transfers does, what the block clock does, and what follows a large stablecoin alert.
Writes out/e/after_evaluation.txt.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np

import p1_event_study as P
import rules
import wa_common as C

lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


def main():
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    F = rules.btc_features()
    t, d = F["t"], F["dir"]
    e = M.idx(t // 60) + 1
    day = t // 86400
    tx = F["has_tx"] == 1
    real, internal = tx & (F["internal_any"] == 0), tx & (F["internal_any"] == 1)
    strict = tx & ((F["rep_lot"] == 1) | (F["link_same"] == 1) | (F["sweep"] == 1) | (F["returns_to_sender"] == 1))
    per = {"2023-24 (search)": t < P.SPLIT, "2025-26 (test)": t >= P.SPLIT}

    def cell(m, sign, H, entry=e):
        y = sign[m] * M.ret(entry[m], entry[m] + H)
        return f"{np.nanmean(y):+6.2f} (t {P.day_t(y, day[m]):+5.2f}, n {int(np.isfinite(y).sum())})"

    say("=== 1. Same-entity transfers removed or not: copy-signed return, bps (to an exchange = short, from = long), alert clock")
    for H in (5, 15, 60, 240):
        for pn, pm in per.items():
            say(f"   {H:>4d} min  {pn:<17s} all {cell(pm & tx, d, H)} | not flagged {cell(pm & real, d, H)} | flagged {cell(pm & internal, d, H)} | strict flags only {cell(pm & strict, d, H)}")
    say("\n=== 2. Deposits and withdrawals separately, not flagged, alert clock (short after deposits, long after withdrawals)")
    for H in (5, 15, 60):
        for pn, pm in per.items():
            say(f"   {H:>4d} min  {pn:<17s} deposits {cell(pm & real & (d < 0), d, H)} | withdrawals {cell(pm & real & (d > 0), d, H)}")
    say("\n=== 3. Short after every directional Bitcoin alert, whatever its direction (the dip after the post)")
    short = -np.ones(len(t))
    for H in (5, 15):
        for pn, pm in per.items():
            say(f"   {H:>4d} min  {pn:<17s} all alerts {cell(pm, short, H)} | deposits {cell(pm & (d < 0), short, H)} | withdrawals {cell(pm & (d > 0), short, H)}")
    say("\n=== 4. Block clock against alert clock, not flagged, copy-signed, bps")
    eb = np.full(len(t), -10 ** 9, np.int64)
    ok = np.isfinite(F["bt"])
    eb[ok] = M.idx(F["bt"][ok].astype(np.int64) // 60) + 1
    for H in (5, 15, 60):
        for pn, pm in per.items():
            m = pm & real & ok
            say(f"   {H:>4d} min  {pn:<17s} alert clock {cell(m, d, H)} | block clock {cell(m, d, H, eb)}")
    lead = t[ok] - F["bt"][ok]
    for pn, pm in per.items():
        say(f"   alert posted after the block, {pn}: median {np.median(lead[pm[ok]]):.0f} s (10th pct {np.quantile(lead[pm[ok]], .1):.0f}, 90th pct {np.quantile(lead[pm[ok]], .9):.0f})")
    # second-level path around the block, by period
    px = {}
    with gzip.open(os.path.join(C.OUT, "s5", "btc_block_px_1s.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            px[int(r["id"])] = r
    cols = ["p_m300", "p_m60", "p_p0", "p_p30", "p_p60", "p_p120", "p_p300", "p_p600", "p_p900"]
    say("\n=== 5. Price path around the block with 1-second prices: Bitcoin's move from the block time, bps, NOT signed (minus = price lower than at the block)")
    ids = F["id"].astype(np.int64)
    for pn, pm in per.items():
        for label, m in (("deposits", pm & tx & (d < 0)), ("withdrawals", pm & tx & (d > 0))):
            rows = []
            for i in ids[m]:
                p = px.get(int(i))
                if p:
                    try:
                        b = float(p["p_p0"])
                        rows.append([1e4 * np.log(float(p[c]) / b) for c in cols])
                    except (ValueError, ZeroDivisionError):
                        pass
            a = np.array(rows)
            say(f"   {pn:<17s} {label:<12s} n {len(a):>5d}: " + ", ".join(f"{c[2:].replace('m', '-').replace('p', '+')}s {v:+.2f}" for c, v in zip(cols, a.mean(0))))
    with open(os.path.join(C.OUT, "e", "after_evaluation.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
