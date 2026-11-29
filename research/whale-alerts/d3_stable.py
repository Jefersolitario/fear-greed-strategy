"""Filter search, family G: stablecoin alerts as a signal for Bitcoin. DISCOVERY ONLY (alerts before 2025-01-01).

Dollars arriving at an exchange = long Bitcoin; dollars leaving = short. Mints = long, burns = short (if the
non-transfer messages have been collected). Writes out/d/stable_cells.csv and out/d/stable_discovery.txt.
"""
from __future__ import annotations

import csv
import gzip
import os
import re

import numpy as np

import dsearch as D
import p1_event_study as P
import wa_common as C

STABLES = ("USDT", "USDC", "PYUSD", "FDUSD", "DAI", "TUSD", "USDE", "USDS", "USD1", "RLUSD", "BUSD", "USDP")
lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


def trailing_sum(t, w, window):
    """Sum of w over the events strictly before each one and within `window` seconds (t sorted)."""
    cs = np.concatenate([[0.0], np.cumsum(w)])
    lo = np.searchsorted(t, t - window, side="left")
    hi = np.searchsorted(t, t, side="left")
    return cs[hi] - cs[lo]


def load_transfers():
    rows = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    for r in rows:
        r["t"] = int(C.parse_utc(r["utc"]).timestamp())
    rows.sort(key=lambda r: (r["t"], int(r["id"])))
    return rows


def load_mints():
    """Mint and burn messages: (t, sym, usd, +1 mint / -1 burn, where)."""
    path = os.path.join(C.OUT, "s1", "other_messages.csv.gz")
    out = []
    if not os.path.exists(path):
        return out
    pat = re.compile(r"([\d,]+(?:\.\d+)?)\s*#?\$?([A-Za-z0-9]+)\s*\(([\d,]+(?:\.\d+)?)\s*USD\)\s*(minted|burned)\s*at\s*(.+?)(?:\s*\||\s*Details|\s*https?:|$)", re.I)
    with gzip.open(path, "rt", newline="") as f:
        for r in csv.DictReader(f):
            m = pat.search(r["text"])
            if m and m[2].upper() in STABLES:
                out.append({"t": int(C.parse_utc(r["utc"]).timestamp()), "sym": m[2].upper(), "usd": float(m[3].replace(",", "")),
                            "dir": 1 if m[4].lower() == "minted" else -1, "where": C.norm_entity(m[5])})
    out.sort(key=lambda r: r["t"])
    return out


def main():
    os.makedirs(os.path.join(C.OUT, "d"), exist_ok=True)
    allrows = load_transfers()
    st = [r for r in allrows if r["sym"] in STABLES and r["kind"] in ("to_exchange", "from_exchange")]
    btc = [r for r in allrows if r["sym"] == "BTC" and r["kind"] in ("to_exchange", "from_exchange")]
    t_all = np.array([r["t"] for r in st], np.int64)
    usd_all = np.array([float(r["usd"]) for r in st])
    d_all = np.array([1.0 if r["kind"] == "to_exchange" else -1.0 for r in st])          # for Bitcoin
    # trailing features use only earlier alerts, so they may be computed on the whole stream before the cut
    flow = {w: trailing_sum(t_all, d_all * usd_all / 1e6, w * 60) for w in (60, 240, 1440)}
    count60 = trailing_sum(t_all, np.ones(len(st)), 3600)
    gap = np.diff(np.concatenate([[t_all[0] - 10 ** 7], t_all]))
    order = np.argsort(np.argsort(usd_all))
    size_rank = np.empty(len(st))
    for i in range(len(st)):                                   # rank within the trailing 90 days
        lo = np.searchsorted(t_all, t_all[i] - 90 * 86400)
        prev = usd_all[lo:i]
        size_rank[i] = np.mean(prev <= usd_all[i]) if len(prev) >= 20 else np.nan
    del order
    tb = np.array([r["t"] for r in btc], np.int64)
    wb = np.array([(1.0 if r["kind"] == "from_exchange" else -1.0) * float(r["usd"]) / 1e6 for r in btc])   # + = Bitcoin leaving exchanges
    csb = np.concatenate([[0.0], np.cumsum(wb)])
    btcflow240 = csb[np.searchsorted(tb, t_all, side="left")] - csb[np.searchsorted(tb, t_all - 240 * 60, side="left")]

    keep = t_all < P.SPLIT                                      # ---- discovery only from here on ----
    st = [r for r, k in zip(st, keep) if k]
    t, d, usd = t_all[keep], d_all[keep], usd_all[keep]
    flow = {w: v[keep] for w, v in flow.items()}
    count60, gap, size_rank, btcflow240 = count60[keep], gap[keep], size_rank[keep], btcflow240[keep]
    S = D.Search(t, d)
    n = S.n
    sym = np.array([r["sym"] for r in st])
    venue = np.array([C.entity_key(r["dst"] if r["kind"] == "to_exchange" else r["src"]) for r in st])
    other = np.array([C.entity_key(r["src"] if r["kind"] == "to_exchange" else r["dst"]) for r in st])
    hour = (t % 86400) // 3600
    wd = ((t // 86400) + 4) % 7
    pre60, pre240 = d * S.past(60), d * S.past(240)
    say(f"stablecoin discovery sample: {n} directional alerts before 2025-01-01 ({int((d > 0).sum())} to exchanges = long, {int((d < 0).sum())} from exchanges = short); "
        f"USDT {int((sym == 'USDT').sum())}, USDC {int((sym == 'USDC').sum())}")
    say("venues:", dict(zip(*np.unique(venue, return_counts=True))))
    say("other side:", {k: int(v) for k, v in zip(*np.unique(other, return_counts=True)) if v >= 15})

    atoms = {"all": np.ones(n, bool), "USDT": sym == "USDT", "USDC": sym == "USDC",
             "other side: Tether Treasury": other == "tethertreasury", "other side: USDC Treasury": other == "usdctreasury",
             "other side: any treasury": np.isin(other, ["tethertreasury", "usdctreasury"]), "other side: not a treasury": ~np.isin(other, ["tethertreasury", "usdctreasury"]),
             "other side: unknown wallet": other == "unknownwallet",
             "venue: binance": venue == "binance", "venue: bitfinex": venue == "bitfinex", "venue: kraken": venue == "kraken",
             "venue: coinbase (both)": np.isin(venue, ["coinbase", "coinbaseinstitutional"]), "venue: okx/htx/bybit": np.isin(venue, ["okex", "okx", "htx", "huobi", "bybit"]),
             "venue: not bitfinex": venue != "bitfinex",
             "size: 100M USD or more": usd >= 1e8, "size: 250M USD or more": usd >= 2.5e8, "size: 500M USD or more": usd >= 5e8,
             "size: top third (90-day rank)": size_rank >= 2 / 3, "size: top tenth": size_rank >= 0.9,
             "hours: 00-07 UTC": hour < 7, "hours: 07-13 UTC": (hour >= 7) & (hour < 13), "hours: 13-21 UTC": (hour >= 13) & (hour < 21), "hours: 21-24 UTC": hour >= 21,
             "weekend": wd >= 5,
             "first after 6 quiet hours": gap >= 6 * 3600, "burst: 3 or more stablecoin alerts in the last hour": count60 >= 3,
             "hour's stablecoin flow agrees, 200M or more": d * flow[60] >= 200, "4h stablecoin flow agrees, 500M or more": d * flow[240] >= 500,
             "24h stablecoin flow agrees, 1bn or more": d * flow[1440] >= 1000, "24h stablecoin flow disagrees": d * flow[1440] < 0,
             "Bitcoin moved the trade's way in the last hour (20 bps)": pre60 >= 20, "Bitcoin moved against in the last hour (20 bps)": pre60 <= -20,
             "Bitcoin moved the trade's way in the last 4 hours (50 bps)": pre240 >= 50, "Bitcoin moved against in the last 4 hours (50 bps)": pre240 <= -50,
             "Bitcoin alerts of the last 4 hours agree (200M or more)": d * btcflow240 >= 200, "Bitcoin alerts of the last 4 hours disagree (200M or more)": d * btcflow240 <= -200}
    sides = {"dollars to exchanges (long)": d > 0, "dollars from exchanges (short)": d < 0, "both sides": np.ones(n, bool)}
    for sname, sm in sides.items():
        for aname, am in atoms.items():
            S.add(f"{sname} | {aname}", sm & np.nan_to_num(np.asarray(am, float), nan=0).astype(bool))
    cells = S.run()
    say(f"cells tried: {len(cells)} ({len(S.masks)} subsets x {len(S.holds)} holds)")
    say("\n=== Best-of-family check (day-shift placebo)")
    D.report_family(S, "stablecoin transfers", say)
    ok = [c for c in cells if np.isfinite(c["t"])]
    D.show(say, "Top 25 by t", sorted(ok, key=lambda c: -c["t"]))
    D.show(say, "Bottom 15 by t", sorted(ok, key=lambda c: c["t"]), 15)
    D.show(say, "Top 20 by mean", sorted(ok, key=lambda c: -c["mean"]), 20)
    cand = D.candidates(ok)
    say(f"\ncandidates (gross mean above 14 bps, t >= 2.5, same sign in both years): {len(cand)}")
    D.show(say, "Candidates", cand, 30)
    for c in cand[:10]:
        p, mu, sd = S.cell_placebo(c)
        say(f"   placebo for [{c['cell']} | {c['H']}m]: share of shifts with a mean at least as high {p:.3f} (shift mean {mu:+.1f}, sd {sd:.1f})")
    D.show(say, "Every atom, both sides and each side, 60 minutes and 24 hours", sorted([c for c in ok if c["H"] in (60, 1440)], key=lambda c: (c["cell"], c["H"])), 400)
    with open(os.path.join(C.OUT, "d", "stable_cells.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cells[0]))
        w.writeheader()
        w.writerows(cells)

    # ---- mints and burns ----
    mints = [m for m in load_mints() if m["t"] < P.SPLIT]
    if mints:
        tm = np.array([m["t"] for m in mints], np.int64)
        dm = np.array([float(m["dir"]) for m in mints])
        um = np.array([m["usd"] for m in mints])
        sm_ = np.array([m["sym"] for m in mints])
        S2 = D.Search(tm, dm, min_n=40)
        say(f"\nmints and burns before 2025-01-01: {len(mints)} ({int((dm > 0).sum())} mints, {int((dm < 0).sum())} burns); USDT {int((sm_ == 'USDT').sum())}, USDC {int((sm_ == 'USDC').sum())}")
        for sname, sm in {"mints (long)": dm > 0, "burns (short)": dm < 0, "both": np.ones(len(mints), bool)}.items():
            for aname, am in {"all": np.ones(len(mints), bool), "USDT": sm_ == "USDT", "USDC": sm_ == "USDC", "500M USD or more": um >= 5e8, "1bn USD or more": um >= 1e9,
                              "under 200M USD": um < 2e8}.items():
                S2.add(f"{sname} | {aname}", sm & am)
        c2 = S2.run()
        if c2:
            D.report_family(S2, "mints and burns", say)
            D.show(say, "Mints and burns, every cell", sorted(c2, key=lambda c: (c["cell"], c["H"])), 200)
            say(f"candidates among mints and burns: {len(D.candidates(c2))}")
    else:
        say("\nmint and burn messages not collected yet")
    # ---- family F: dormant Bitcoin addresses waking up (short) ----
    path = os.path.join(C.OUT, "s1", "other_messages.csv.gz")
    if os.path.exists(path):
        pat = re.compile(r"dormant address containing ([\d,]+(?:\.\d+)?)\s*#?BTC\s*\(([\d,]+(?:\.\d+)?)\s*USD\).*?after ([\d.]+) years", re.I)
        dm_ = []
        with gzip.open(path, "rt", newline="") as f:
            for r in csv.DictReader(f):
                m = pat.search(r["text"])
                tt = int(C.parse_utc(r["utc"]).timestamp())
                if m and tt < P.SPLIT:
                    dm_.append((tt, float(m[1].replace(",", "")), float(m[2].replace(",", "")), float(m[3])))
        if len(dm_) >= 40:
            dm_.sort()
            tdo = np.array([x[0] for x in dm_], np.int64); usd_do = np.array([x[2] for x in dm_]); yrs = np.array([x[3] for x in dm_])
            S3 = D.Search(tdo, -np.ones(len(dm_)), min_n=40)
            say(f"\ndormant Bitcoin addresses activated before 2025-01-01: {len(dm_)} (short Bitcoin)")
            for aname, am in {"all": np.ones(len(dm_), bool), "5M USD or more": usd_do >= 5e6, "50M USD or more": usd_do >= 5e7, "asleep 10 years or more": yrs >= 10}.items():
                S3.add(f"dormant wallets (short) | {aname}", am)
            c3 = S3.run()
            if c3:
                D.report_family(S3, "dormant wallets", say)
                D.show(say, "Dormant wallets, every cell", sorted(c3, key=lambda c: (c["cell"], c["H"])), 100)
                say(f"candidates among dormant wallets: {len(D.candidates(c3))}; fade candidates: {len([c for c in c3 if -c['mean'] > C.ROUND_TRIP_BPS and c['t'] <= -2.5 and c['mean_2023'] < 0 and c['mean_2024'] < 0])}")
    with open(os.path.join(C.OUT, "d", "stable_discovery.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
