"""Filter search: stablecoin rules that do not depend on the tracker's reporting floor. DISCOVERY ONLY for returns.

The tracker posted stablecoin transfers from 50M USD in 2023-24 and from 100M USD from 2025 (counts by quarter, no
returns, in out/d/stable_variants.txt). A fixed 100M threshold is therefore a different rule after 2024: every alert
passes it. Two variants keep their meaning:
  - rank: the alert is in the top X of the stablecoin exchange alerts of the trailing 90 days, by USD;
  - surge: the USD moved by stablecoin exchange alerts in the last 24 hours is in the top X of the trailing 90 days.
Signals use earlier alerts only. Returns are joined only before 2025-01-01. The time each rule spends in the market
is also shown for 2025-26, because that needs no return.
"""
from __future__ import annotations

import collections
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
    print(s, flush=True)
    lines.append(s)


def stable_stream():
    rows = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] in ("USDT", "USDC") and r["kind"] in ("to_exchange", "from_exchange"):
                rows.append((int(C.parse_utc(r["utc"]).timestamp()), float(r["usd"]), r["kind"] == "to_exchange", r["utc"]))
    rows.sort()
    return rows


def trailing_rank(t, usd, days=90, min_prev=20):
    """Share of the alerts of the trailing `days` (strictly earlier) that are no larger than this one."""
    out = np.full(len(t), np.nan)
    for i in range(len(t)):
        lo = np.searchsorted(t, t[i] - days * 86400)
        prev = usd[lo:i]
        if len(prev) >= min_prev:
            out[i] = np.mean(prev <= usd[i])
    return out


def surge_hours(t, usd, h0, h1, window_h=24, days=90):
    """For every whole hour in [h0, h1) (epoch hours): USD of the alerts posted in the `window_h` hours before it, and the
    share of the trailing `days` of hours whose value was no larger (NaN until there are 30 days of history)."""
    hours = np.arange(h0, h1)
    cs = np.concatenate([[0.0], np.cumsum(usd)])
    s = cs[np.searchsorted(t, hours * 3600, side="left")] - cs[np.searchsorted(t, (hours - window_h) * 3600, side="left")]
    pct = np.full(len(hours), np.nan)
    L = days * 24
    for i in range(30 * 24, len(hours)):
        prev = s[max(0, i - L):i]
        pct[i] = np.mean(prev <= s[i])
    return hours, s, pct


def time_in_market(entry_min, W, lo_min, hi_min):
    n = hi_min - lo_min
    pos = np.zeros(n + 1, bool)
    for a in entry_min:
        a -= lo_min
        if 0 <= a < n:
            pos[a:min(a + W, n)] = True
    return float(pos[:n].mean())


def main():
    os.makedirs(os.path.join(C.OUT, "d"), exist_ok=True)
    rows = stable_stream()
    t = np.array([r[0] for r in rows], np.int64)
    usd = np.array([r[1] for r in rows])
    q = collections.Counter(); qb = collections.Counter(); mn = collections.defaultdict(lambda: 1e18)
    for r in rows:
        k = r[3][:4] + "Q" + str((int(r[3][5:7]) - 1) // 3 + 1)
        q[k] += 1; qb[k] += r[1] >= 1e8; mn[k] = min(mn[k], r[1])
    say("stablecoin exchange alerts by quarter (counts only): quarter, alerts, of which 100M USD or more, smallest posted (M USD)")
    for k in sorted(q):
        say(f"   {k} {q[k]:5d} {qb[k]:5d} {mn[k] / 1e6:8.1f}")
    rank = trailing_rank(t, usd)
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    i0, i1 = int(M.idx(C.START.timestamp() // 60)), int(M.idx(P.SPLIT // 60))
    iend = M.n - 1
    e_all = M.idx(t // 60) + 1
    disc = t < P.SPLIT
    h0, h1 = int(C.START.timestamp() // 3600), int((M.start_ms // 1000 + M.n * 60) // 3600)
    hours, s24, pct24 = surge_hours(t, usd, h0, h1)
    e_hours = M.idx(hours * 60)                                  # the hour boundary itself: every alert counted was posted before it
    hdisc = hours * 3600 < P.SPLIT

    say(f"\n{'rule':<58s} {'hold':>6s} {'in mkt 23-24':>12s} {'in mkt 25-26':>12s} {'net/day':>8s} {'Sharpe':>7s} {'alpha/d':>8s} {'t':>6s} {'p(net)':>7s} {'p(alpha)':>8s} {'2023':>7s} {'2024':>7s}")

    def line(name, e_d, e_e, W):
        o = D.state_report(M, e_d, np.ones(len(e_d)), W, i0, i1)
        net = D.state_daily(M, e_d, np.ones(len(e_d)), W, i0, i1)[0]
        tim = time_in_market(e_e, W, i1, iend)
        say(f"{name:<58s} {W:>5d}m {o['in_market']:>12.2f} {tim:>12.2f} {o['net_bps_day']:>+8.2f} {o['sharpe_net']:>+7.2f} {o['alpha_bps_day']:>+8.2f} {o['alpha_t']:>+6.2f} "
            f"{o['placebo_p_net']:>7.3f} {o['placebo_p_alpha']:>8.3f} {net[:365].mean():>+7.2f} {net[365:].mean():>+7.2f}")

    for W in (1440, 2880):
        m = usd >= 1e8
        line("fixed: 100M USD or more", e_all[m & disc], e_all[m & ~disc], W)
        for x in (0.5, 0.67, 0.75, 0.9):
            m = rank >= x
            line(f"rank: top {1 - x:.0%} of the trailing 90 days", e_all[m & disc], e_all[m & ~disc], W)
    for x in (0.67, 0.75, 0.9):
        on = pct24 >= x
        line(f"surge: last 24h of alert USD in the top {1 - x:.0%} of 90 days", e_hours[on & hdisc], e_hours[on & ~hdisc], 60)
    for x in (0.75, 0.9):
        on = pct24 >= x
        line(f"surge top {1 - x:.0%}, then held 24h", e_hours[on & hdisc], e_hours[on & ~hdisc], 1440)
    with open(os.path.join(C.OUT, "d", "stable_variants.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
