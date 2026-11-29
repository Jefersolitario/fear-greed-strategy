"""Case studies asked for after the filter search (29 Nov 2026). Description only, post hoc, no rule is tested here.

1. The Binance hack of 29 Oct 2026 and the Bybit hack of 21 Feb 2025: what the tracker posted, when, how the copy
   rule and the same-entity flags read it, and what Bitcoin did minute by minute.
2. How often the same footprint (a burst of large withdrawals from one exchange in several coins) appears in the
   whole history, and what followed.
3. Alerts that name a known seller or a hacker.
Writes out/e/hack_cases.txt.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import gzip
import os

import numpy as np

import p1_event_study as P
import wa_common as C

lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


def ts(s):
    return int(C.parse_utc(s).timestamp())


def main():
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    px = lambda t: float(np.exp(M.lo[int(M.idx(t // 60))]))
    chg = lambda a, b: 1e4 * (M.lo[int(M.idx(b // 60))] - M.lo[int(M.idx(a // 60))])
    A = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            r["t"] = ts(r["utc"]); r["usd"] = float(r["usd"])
            A.append(r)
    A.sort(key=lambda r: r["t"])
    F = {}
    with gzip.open(os.path.join(C.OUT, "d", "features.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            F[r["id"]] = r

    def case(name, t0s, t1s, exch, marks):
        t0, t1 = ts(t0s), ts(t1s)
        say(f"\n=== {name}")
        say("tracker posts from the exchange in the window (UTC), Bitcoin's price at the post, and how the rules read a Bitcoin alert:")
        first = None
        for r in A:
            if t0 <= r["t"] <= t1 and exch in (r["src"], r["dst"]) and r["usd"] >= 5e7:
                extra = ""
                if r["sym"] == "BTC" and r["id"] in F:
                    f = F[r["id"]]
                    extra = f"   copy rule: {'LONG' if f['dir'] == '1' else 'SHORT' if f['dir'] == '-1' else 'none'}; same-entity flag: {'yes' if f['internal_any'] == '1' else 'no'}"
                say(f"   {r['utc'][11:19]} {r['sym']:>5s} {r['usd'] / 1e6:>6.0f}M  {r['src']} -> {r['dst']}   BTC {px(r['t']):,.0f}{extra}")
                first = first or r["t"]
        say("Bitcoin from the first post of the window:")
        for m in (5, 15, 30, 60, 120, 240, 480, 1440):
            say(f"   +{m:>4d} min: {chg(first, first + m * 60) / 100:+.2f}%   (price {px(first + m * 60):,.0f})")
        i0, i1 = int(M.idx(first // 60)), int(M.idx(first // 60)) + 1440
        k = int(np.argmin(M.lo[i0:i1]))
        say(f"   low of the next 24h: {1e2 * (M.lo[i0 + k] - M.lo[i0]):+.2f}% after {k} minutes")
        say("Bitcoin between the marks:")
        prev = None
        for label, when in marks:
            w = ts(when)
            say(f"   {when[11:16]} UTC  {label:<58s} BTC {px(w):,.0f}" + (f"   ({chg(prev, w) / 100:+.2f}% since the previous mark)" if prev else ""))
            prev = w
        # the five largest 5-minute falls of the window
        i0, i1 = int(M.idx(t0 // 60)), int(M.idx(t1 // 60))
        r5 = 1e2 * (M.lo[i0 + 5:i1] - M.lo[i0:i1 - 5])
        idx = np.argsort(r5)[:40]
        seen, out = [], []
        for j in idx:
            if all(abs(j - s_) > 10 for s_ in seen):
                seen.append(j); out.append(j)
            if len(out) == 4:
                break
        say("largest 5-minute falls in the window: " + "; ".join(f"{dt.datetime.fromtimestamp((M.start_ms // 60000 + i0 + j) * 60, C.UTC).strftime('%H:%M')} {r5[j]:+.2f}%" for j in sorted(out)))

    case("Binance hack, 29 Oct 2026 (theft began 20:05 UTC on XRP, 20:20 on Ethereum and Bitcoin, per the public timeline)",
         "2026-10-29T19:30:00Z", "2026-10-30T02:00:00Z", "binance",
         [("one hour before the theft", "2026-10-29T19:05:00Z"), ("theft begins (XRP)", "2026-10-29T20:05:00Z"), ("tracker's first post: XRP leaves Binance", "2026-10-29T20:06:00Z"),
          ("tracker's first Bitcoin post: 7,636 BTC leave Binance", "2026-10-29T20:30:00Z"), ("last of the four Bitcoin posts", "2026-10-29T20:34:00Z"),
          ("Tether freezes wallets", "2026-10-29T21:01:00Z"), ("tracker posts the first freeze", "2026-10-29T21:10:00Z"),
          ("tracker's first post labelled as the hack", "2026-10-29T21:41:00Z"), ("midnight", "2026-10-30T00:00:00Z"), ("next morning", "2026-10-30T08:00:00Z")])
    case("Bybit hack, 21 Feb 2025 (cold wallet drained 14:13-14:16 UTC; the chief executive confirmed at 15:44 UTC)",
         "2025-02-21T13:30:00Z", "2025-02-21T20:00:00Z", "bybit",
         [("one hour before", "2025-02-21T13:15:00Z"), ("drain", "2025-02-21T14:16:00Z"), ("one hour later", "2025-02-21T15:16:00Z"), ("chief executive confirms", "2025-02-21T15:44:00Z"),
          ("one hour after confirmation", "2025-02-21T16:44:00Z"), ("end of day", "2025-02-21T23:59:00Z")])

    # ---- 2. the footprint in the whole history ----
    say("\n=== The same footprint in the whole history: within 30 minutes, withdrawals from one exchange to non-exchange wallets in at least 3 different coins, 500M USD or more in total")
    out = collections.defaultdict(list)
    for r in A:
        if r["kind"] == "from_exchange":
            out[r["src"]].append(r)
    hits = []
    for ex, rs in out.items():
        j0, last = 0, -10 ** 12
        for j, r in enumerate(rs):
            while rs[j0]["t"] < r["t"] - 1800:
                j0 += 1
            w = rs[j0:j + 1]
            if len({x["sym"] for x in w}) >= 3 and sum(x["usd"] for x in w) >= 5e8 and r["t"] - last > 86400:
                hits.append((r["t"], ex, len(w), len({x["sym"] for x in w}), sum(x["usd"] for x in w)))
                last = r["t"]
    hits.sort()
    say(f"   found {len(hits)} bursts since 2023; Bitcoin after the alert that completes the burst:")
    rr = []
    for t, ex, n, k, usd in hits:
        if int(M.idx(t // 60)) + 1441 >= M.n:
            continue
        r1, r4, r24 = chg(t, t + 3600) / 100, chg(t, t + 4 * 3600) / 100, chg(t, t + 86400) / 100
        rr.append((r1, r4, r24))
        say(f"   {dt.datetime.fromtimestamp(t, C.UTC).strftime('%Y-%m-%d %H:%M')} {ex:<22s} {n:>2d} alerts, {k} coins, {usd / 1e9:5.2f}bn USD   +1h {r1:+.2f}%  +4h {r4:+.2f}%  +24h {r24:+.2f}%")
    if rr:
        a = np.array(rr)
        say(f"   mean +1h {a[:, 0].mean():+.2f}%, +4h {a[:, 1].mean():+.2f}%, +24h {a[:, 2].mean():+.2f}%; share followed by a fall over 24h: {np.mean(a[:, 2] < 0):.0%} of {len(a)}")

    # ---- 3. alerts that name a known seller or a hacker ----
    say("\n=== Alerts that name a seller with a known reason to sell, or a hacker (any coin): Bitcoin afterwards")
    groups = {"mtgox": ("mtgox",), "ftx estate / alameda": ("ftx estate account", "alameda research", "ftx estate account / hack?"), "celsius": ("celsius",),
              "genesis trading": ("genesis trading",), "hack or exploit wallets": ("binance hack 2026", "kelp dao exploiter", "euler finance exploiter", "liquid hack", "axie infinity ronin bridge"),
              "jump trading": ("jump trading",), "wintermute": ("wintermute",)}
    for g, names in groups.items():
        ev = [r for r in A if r["src"] in names or r["dst"] in names]
        ev = [r for r in ev if int(M.idx(r["t"] // 60)) + 1441 < M.n]
        if not ev:
            continue
        days = len({r["t"] // 86400 for r in ev})
        m = lambda h: np.mean([chg(r["t"], r["t"] + h * 60) for r in ev])
        say(f"   {g:<26s} {len(ev):>3d} alerts on {days:>3d} days: +15 min {m(15):+6.1f} bps, +1h {m(60):+6.1f}, +4h {m(240):+6.1f}, +24h {m(1440):+7.1f}")
    with open(os.path.join(C.OUT, "e", "hack_cases.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
