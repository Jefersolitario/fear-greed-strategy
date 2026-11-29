"""Filter search, step 2, Bitcoin alerts: DISCOVERY ONLY. Every alert from 2025-01-01 on is dropped before any
return is joined (dsearch.Search refuses them).

Every atom (one feature condition), alone and combined with "not an internal transfer", on each side, on each clock
(alert post, block, first seen by the network) and each hold (5 minutes to 24 hours). The best cells are compared with
the best of the same family when all alerts are moved by whole days. Then the multi-hour state rules on the cleaned
alerts. Writes out/d/discovery_cells.csv and out/d/discovery.txt.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np

import dsearch as D
import p1_event_study as P
import wa_common as C

RETAIL = ["binance", "okex", "okx", "bybit", "kraken", "bitfinex", "bitstamp", "kucoin", "huobi", "htx", "gateio", "gate", "bitget", "mexc",
          "cryptocom", "upbit", "bithumb", "bitflyer", "binanceus", "bittrex", "bitmex", "coincheck", "deribit", "poloniex"]
NUM = ("usd", "size_pct", "gap_prev_s", "n_prev60", "rep_lot", "netflow60_musd", "netflow240_musd", "pre10_bps", "pre60_bps", "pre240_bps", "absvol60_bps", "bt", "fs",
       "ni", "no", "nia", "noa", "age_days", "share_back_to_sender", "largest_out_share", "alert_share_of_tx", "fee_sat_vb", "delay_s", "link_same", "link_other_exchange",
       "round_trip", "repeat_counterparty", "sweep", "batch", "returns_to_sender", "internal_any", "has_tx", "new_wallet", "hour", "weekday", "dest_found")
lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    lines.append(s)


def num(col):
    return np.array([float(v) if v not in ("", None) else np.nan for v in col])


def main():
    with gzip.open(os.path.join(C.OUT, "d", "features.csv.gz"), "rt", newline="") as f:
        R = [r for r in csv.DictReader(f) if int(r["t"]) < P.SPLIT and int(r["dir"]) != 0]      # discovery only
    t = np.array([int(r["t"]) for r in R], np.int64)
    d = num([r["dir"] for r in R])
    S = D.Search(t, d)
    n = S.n
    F = {k: num([r[k] for r in R]) for k in NUM}
    venue = np.array([C.entity_key(r["venue"]) for r in R])
    other_kind = np.array([r["other_kind"] for r in R])
    tx = F["has_tx"] == 1
    has_chain = bool(tx.sum() > 0)
    say(f"discovery sample: {n} directional Bitcoin alerts before 2025-01-01 ({int((d < 0).sum())} deposits, {int((d > 0).sum())} withdrawals); "
        f"with their transaction: {int(tx.sum())}; with a first-seen time: {int(np.isfinite(F['fs']).sum())}; with coin age: {int(np.isfinite(F['age_days']).sum())}")
    if has_chain:
        S.add_clock("block", F["bt"])
        lead = t - F["bt"]
        say(f"alert posted after the block by: median {np.nanmedian(lead):.0f} s (10th pct {np.nanquantile(lead, .1):.0f}, 90th pct {np.nanquantile(lead, .9):.0f}); "
            f"alerts whose block time is after the post: {int(np.nansum(lead < 0))}")
        if np.isfinite(F["fs"]).sum() > 300:
            S.add_clock("firstseen", F["fs"])
            say(f"alert posted after the first sighting by: median {np.nanmedian(t - F['fs']):.0f} s")
        say("internal-transfer flags, deposits / withdrawals: " + "; ".join(
            f"{k} {int(np.nansum(F[k][d < 0] == 1))} / {int(np.nansum(F[k][d > 0] == 1))}" for k in ("rep_lot", "link_same", "round_trip", "sweep", "batch", "returns_to_sender", "internal_any")))

    q = lambda x, p: np.nanquantile(x, p)
    aligned60 = d * F["pre60_bps"]
    flow60 = -d * F["netflow60_musd"]                    # positive: the hour's net flow points the same way as this alert
    atoms = {"all": np.ones(n, bool),
             "venue: retail spot exchanges": np.isin(venue, RETAIL),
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
        clean = tx & (F["internal_any"] == 0)
        atoms |= {"chain: not internal (no flag)": clean, "chain: internal (any flag)": tx & (F["internal_any"] == 1),
                  "chain: linked to the same exchange": F["link_same"] == 1, "chain: coins seen at this exchange before": F["round_trip"] == 1,
                  "chain: repeat counterparty address": F["repeat_counterparty"] == 1,
                  "chain: counterparty never seen": tx & (F["repeat_counterparty"] == 0) & (F["round_trip"] == 0) & (F["link_same"] == 0) & (F["link_other_exchange"] == 0),
                  "chain: counterparty linked to another exchange": F["link_other_exchange"] == 1,
                  "chain: sweep or batch": (F["sweep"] == 1) | (F["batch"] == 1), "chain: one input address": F["nia"] == 1, "chain: 1-2 outputs": F["no"] <= 2,
                  "chain: alert is 90%+ of the transaction": F["alert_share_of_tx"] >= 0.9,
                  "chain: coins older than 1 year": F["age_days"] >= 365, "chain: coins older than 155 days": F["age_days"] >= 155,
                  "chain: coins 30-155 days": (F["age_days"] >= 30) & (F["age_days"] < 155), "chain: coins 1-30 days": (F["age_days"] >= 1) & (F["age_days"] < 30),
                  "chain: coins younger than 1 day": F["age_days"] < 1, "chain: coins younger than 1 hour": F["age_days"] < 1 / 24,
                  "chain: alert within 2 min of the block": F["delay_s"] <= 120, "chain: high fee (top third)": F["fee_sat_vb"] >= q(F["fee_sat_vb"], 2 / 3)}
    sides = {"deposits (short)": d < 0, "withdrawals (long)": d > 0, "both sides": np.ones(n, bool)}
    base = {"": np.ones(n, bool)}
    if has_chain:
        base["not internal & "] = clean
    for sname, sm in sides.items():
        for bname, bm in base.items():
            for aname, am in atoms.items():
                if bname and aname.startswith(("chain: not internal", "chain: internal", "chain: linked to the same", "chain: coins seen at this", "chain: sweep", "repeated lot", "not a repeated")):
                    continue
                S.add(f"{sname} | {bname}{aname}", sm & bm & np.nan_to_num(np.asarray(am, float), nan=0.0).astype(bool))
    cells = S.run()
    say(f"cells tried: {len(cells)} ({len(S.masks)} subsets x {len(S.entry)} clocks x {len(S.holds)} holds), each with at least {S.min_n} alerts")
    with open(os.path.join(C.OUT, "d", "discovery_cells.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cells[0]))
        w.writeheader()
        w.writerows(cells)

    say("\n=== Best-of-family check (day-shift placebo, discovery period)")
    D.report_family(S, "all cells", say)
    short = [c for c in cells if c["H"] <= 60]
    D.report_family(S, "holds up to 60 minutes", say, short)
    ok = [c for c in cells if np.isfinite(c["t"])]
    D.show(say, "Top 30 by t (copy direction)", sorted(ok, key=lambda c: -c["t"]), 30)
    D.show(say, "Top 20 by mean gross return (bps)", sorted(ok, key=lambda c: -c["mean"]), 20)
    D.show(say, "Bottom 20 by t (fade direction)", sorted(ok, key=lambda c: c["t"]), 20)
    cand = D.candidates(ok)
    say(f"\ncandidates (gross mean above the 14 bps cost, t >= 2.5, same sign in 2023 and 2024): {len(cand)} of {len(ok)}")
    D.show(say, "Candidates", cand, 30)
    for c in cand[:12]:
        p, mu, sd = S.cell_placebo(c)
        say(f"   placebo for [{c['cell']} | {c['clock']} | {c['H']}m]: share of shifts with a mean at least as high {p:.3f} (shift mean {mu:+.1f}, sd {sd:.1f})")
    fade = sorted([c for c in ok if -c["mean"] > C.ROUND_TRIP_BPS and c["t"] <= -2.5 and c["mean_2023"] < 0 and c["mean_2024"] < 0], key=lambda c: c["t"])
    say(f"\nfade candidates (the reverse trade beats the cost, t <= -2.5, same sign in both years): {len(fade)}")
    D.show(say, "Fade candidates", fade, 20)

    if has_chain:
        say("\n=== What removing internal transfers does (alert clock)")
        for sname, sm in sides.items():
            for H in (5, 15, 60, 240, 1440):
                row = []
                for label in ("all", "chain: not internal (no flag)", "chain: internal (any flag)"):
                    c = next((c for c in cells if c["cell"] == f"{sname} | {label}" and c["clock"] == "alert" and c["H"] == H), None)
                    row.append(f"{label.split(':')[-1].strip()}: n {c['n']}, {c['mean']:+.2f} bps (t {c['t']:+.2f})" if c else f"{label}: -")
                say(f"   {sname:<20s} {H:>5d}m  " + " | ".join(row))
        say("\n=== What the faster clock does (not internal, 5 and 15 minutes)")
        for sname in sides:
            for H in (5, 15, 60):
                row = []
                for ck in S.entry:
                    c = next((c for c in cells if c["cell"] == f"{sname} | chain: not internal (no flag)" and c["clock"] == ck and c["H"] == H), None)
                    row.append(f"{ck}: {c['mean']:+.2f} (t {c['t']:+.2f}, n {c['n']})" if c else f"{ck}: -")
                say(f"   {sname:<20s} {H:>3d}m  " + " | ".join(row))

    for sname in sides:
        D.show(say, f"Every atom, {sname}, alert clock, 15 minutes, 1 hour and 24 hours",
               sorted([c for c in ok if c["cell"].startswith(sname) and c["clock"] == "alert" and c["H"] in (15, 60, 1440) and " | not internal & " not in c["cell"]],
                      key=lambda c: (c["cell"], c["H"])), 400)

    # ---- state rules on the cleaned alerts ----
    M = S.M
    i0, i1 = int(M.idx(C.START.timestamp() // 60)), int(M.idx(P.SPLIT // 60))
    say("\n=== State rules (hold after the last alert), Bitcoin alerts")
    say(f"{'rule':<62s} {'hold':>6s} {'alerts':>6s} {'in mkt':>6s} {'net/day':>8s} {'Sharpe':>7s} {'alpha/d':>8s} {'t':>6s} {'p(net)':>7s} {'p(alpha)':>8s}")
    sets = {"copy, all alerts": np.ones(n, bool)}
    if has_chain:
        sets |= {"copy, not internal": clean, "copy, internal only": tx & (F["internal_any"] == 1),
                 "deposits not internal -> short": clean & (d < 0), "withdrawals not internal -> long": clean & (d > 0),
                 "deposits not internal, coins older than 155 days -> short": clean & (d < 0) & (F["age_days"] >= 155),
                 "withdrawals not internal to a never-seen wallet -> long": clean & (d > 0) & (F["repeat_counterparty"] == 0) & (F["round_trip"] == 0)}
    e = S.entry["alert"]
    for name, m in sets.items():
        m = np.nan_to_num(np.asarray(m, float)).astype(bool)
        if m.sum() < 40:
            continue
        for W in (240, 1440):
            o = D.state_report(M, e[m], d[m], W, i0, i1)
            say(f"{name:<62s} {W:>5d}m {int(m.sum()):>6d} {o['in_market']:>6.2f} {o['net_bps_day']:>+8.2f} {o['sharpe_net']:>+7.2f} {o['alpha_bps_day']:>+8.2f} {o['alpha_t']:>+6.2f} "
                f"{o['placebo_p_net']:>7.3f} {o['placebo_p_alpha']:>8.3f}")
    with open(os.path.join(C.OUT, "d", "discovery.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
