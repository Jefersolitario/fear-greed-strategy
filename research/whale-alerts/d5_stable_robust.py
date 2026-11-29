"""Filter search: how fragile is the stablecoin rule? DISCOVERY ONLY (2023-01-01 to 2024-12-31).

The first state-rule pass found that holding Bitcoin for a day after a stablecoin alert of 100M USD or more that
involves an exchange beat the day-shift placebo. Before locking anything this script asks, on the same period:
  A. is it timing or regime? the rule with every alert moved by -10..+10 days;
  B. does it depend on the exact threshold and hold? a grid of both;
  C. is it more than price momentum? a rule that is long after Bitcoin's own rises, matched for time in the market,
     and a regression with past returns;
  D. half-years;
  E. best of the whole family of state rules under the placebo.
Writes out/d/stable_robust.txt.
"""
from __future__ import annotations

import csv
import gzip
import os

import numpy as np
import statsmodels.api as sm

import d4_state
import dsearch as D
import p1_event_study as P
import wa_common as C

lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    lines.append(s)


def main():
    rows = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            r["t"] = int(C.parse_utc(r["utc"]).timestamp())
            if r["t"] < P.SPLIT:
                rows.append(r)
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    i0, i1 = int(M.idx(C.START.timestamp() // 60)), int(M.idx(P.SPLIT // 60))
    st = [r for r in rows if r["sym"] in ("USDT", "USDC") and r["kind"] in ("to_exchange", "from_exchange")]
    t = np.array([r["t"] for r in st], np.int64)
    usd = np.array([float(r["usd"]) for r in st])
    to = np.array([r["kind"] == "to_exchange" for r in st])
    e = M.idx(t // 60) + 1
    one = np.ones(len(st))
    base = usd >= 1e8

    say("=== A. Timing or regime? Rule: long for 24h after a stablecoin exchange alert of 100M USD or more; alerts moved by k days")
    say(f"{'k':>4s} {'net/day':>8s} {'alpha/day':>9s} {'Sharpe':>7s}")
    span = ((i1 - i0) // 1440) * 1440
    for k in list(range(-10, 11)):
        ek = (e[base] - i0 + k * 1440) % span + i0
        net, _, mkt, _, _ = D.state_daily(M, ek, one[base], 1440, i0, i1)
        say(f"{k:>+4d} {net.mean():>+8.2f} {D._alpha(net, mkt):>+9.2f} {D.sharpe(net):>+7.2f}" + ("   <- as it happened" if k == 0 else ""))

    say("\n=== B. Threshold and hold grid (any direction -> long): alpha a day (bps) / t / placebo p of the alpha")
    holds = (360, 720, 1440, 2880, 4320)
    say(f"{'threshold':>10s} {'alerts':>6s} " + " ".join(f"{h // 60:>18d}h" for h in holds))
    grid = {}
    for thr in (0, 5e7, 1e8, 1.5e8, 2e8, 3e8, 5e8):
        m = usd >= thr
        cells = []
        for W in holds:
            o = D.state_report(M, e[m], one[m], W, i0, i1)
            grid[(thr, W)] = o
            cells.append(f"{o['alpha_bps_day']:>+6.1f} /{o['alpha_t']:>+5.2f} /{o['placebo_p_alpha']:>5.3f}")
        say(f"{thr / 1e6:>9.0f}M {int(m.sum()):>6d} " + " ".join(f"{c:>19s}" for c in cells))
    say("same, to exchanges only")
    for thr in (0, 5e7, 1e8, 2e8, 5e8):
        m = (usd >= thr) & to
        cells = []
        for W in holds:
            o = D.state_report(M, e[m], one[m], W, i0, i1)
            cells.append(f"{o['alpha_bps_day']:>+6.1f} /{o['alpha_t']:>+5.2f} /{o['placebo_p_alpha']:>5.3f}")
        say(f"{thr / 1e6:>9.0f}M {int(m.sum()):>6d} " + " ".join(f"{c:>19s}" for c in cells))
    say("same, from exchanges only")
    for thr in (0, 5e7, 1e8, 2e8, 5e8):
        m = (usd >= thr) & ~to
        cells = []
        for W in holds:
            o = D.state_report(M, e[m], one[m], W, i0, i1)
            cells.append(f"{o['alpha_bps_day']:>+6.1f} /{o['alpha_t']:>+5.2f} /{o['placebo_p_alpha']:>5.3f}")
        say(f"{thr / 1e6:>9.0f}M {int(m.sum()):>6d} " + " ".join(f"{c:>19s}" for c in cells))

    say("\n=== C. Is it more than price momentum?")
    # hourly grid: forward 24h return on the rule's state and on Bitcoin's own past returns
    hrs = np.arange(i0 + 7 * 1440, i1 - 1440, 60)
    fwd = 1e4 * (M.lo[hrs + 1440] - M.lo[hrs])
    past = {h: 1e4 * (M.lo[hrs] - M.lo[hrs - h]) for h in (60, 240, 1440, 4320, 10080)}
    vol = np.array([np.abs(np.diff(M.lo[h - 1440:h:60])).sum() * 1e4 for h in hrs])
    es = np.sort(e[base])
    state = (np.searchsorted(es, hrs, side="right") - np.searchsorted(es, hrs - 1440, side="right")) > 0      # an alert entered in the last 24h
    cnt = (np.searchsorted(es, hrs, side="right") - np.searchsorted(es, hrs - 1440, side="right")).astype(float)
    def reg(cols, names):
        X = sm.add_constant(np.column_stack(cols))
        f = sm.OLS(fwd, X).fit(cov_type="HAC", cov_kwds={"maxlags": 48})
        say("   " + ", ".join(f"{n} {b:+.3f} (t {t_:+.2f})" for n, b, t_ in zip(["const"] + names, f.params, f.tvalues)))
    say(f"hourly grid, {len(hrs)} hours; forward 24h return (bps); share of hours with the rule on: {state.mean():.2f}")
    say(f"   mean forward 24h return with the rule on {fwd[state].mean():+.1f}, off {fwd[~state].mean():+.1f}")
    reg([state.astype(float)], ["rule on"])
    reg([state.astype(float), past[1440], past[4320], past[10080]], ["rule on", "past 24h", "past 3d", "past 7d"])
    reg([state.astype(float), past[1440], past[4320], past[10080], vol], ["rule on", "past 24h", "past 3d", "past 7d", "activity 24h"])
    reg([np.log1p(cnt), past[1440], past[4320], past[10080]], ["log(1+alerts in 24h)", "past 24h", "past 3d", "past 7d"])
    say(f"   Bitcoin's move in the 24h before the rule switched on: mean {np.mean(1e4 * (M.lo[e[base]] - M.lo[e[base] - 1440])):+.1f} bps; "
        f"in the hour before {np.mean(1e4 * (M.lo[e[base]] - M.lo[e[base] - 60])):+.1f} bps")
    # momentum rules matched for time in the market
    share = state.mean()
    for h in (1440, 4320, 10080):
        q = np.quantile(past[h], 1 - share)
        on = past[h] >= q
        say(f"   momentum rule (long for the next hour whenever the past {h // 1440}d return is in its top {share:.0%}): mean forward 24h {fwd[on].mean():+.1f} bps vs {fwd[~on].mean():+.1f} off")
    both = state & (past[1440] > 0); st_only = state & (past[1440] <= 0)
    say(f"   rule on and Bitcoin up over the last 24h: {fwd[both].mean():+.1f} ({both.mean():.2f} of hours); rule on and Bitcoin down: {fwd[st_only].mean():+.1f} ({st_only.mean():.2f}); "
        f"rule off and up: {fwd[~state & (past[1440] > 0)].mean():+.1f}; rule off and down: {fwd[~state & (past[1440] <= 0)].mean():+.1f}")

    say("\n=== D. Half-years, rule: 100M or more, any direction, 24h")
    net, gross, mkt, share_, chg = D.state_daily(M, e[base], one[base], 1440, i0, i1)
    day0 = (M.start_ms // C.MIN + i0) // 1440
    days = day0 + np.arange(len(net))
    import datetime as dt
    lab = np.array([f"{dt.date.fromordinal(719163 + int(x)).year}H{1 if dt.date.fromordinal(719163 + int(x)).month <= 6 else 2}" for x in days])
    for h in sorted(set(lab)):
        m = lab == h
        say(f"   {h}: net {net[m].mean():+6.2f} bps a day, Sharpe {D.sharpe(net[m]):+.2f}, alpha {D._alpha(net[m], mkt[m]):+6.2f}; holding Bitcoin {mkt[m].mean():+6.2f} a day")
    say(f"   whole period: in the market {share_:.2f} of the time, {chg // 2} round trips, net {net.mean():+.2f} bps a day, Sharpe {D.sharpe(net):.2f}; "
        f"worst day {net.min():+.0f} bps, max drawdown {np.max(np.maximum.accumulate(np.cumsum(net)) - np.cumsum(net)) / 100:.1f}%")
    for lag in (0, 5, 60, 240):
        n2, _, m2, _, _ = D.state_daily(M, e[base] + lag, one[base], 1440, i0, i1)
        say(f"   entering {lag} minutes later: net {n2.mean():+.2f} bps a day, alpha {D._alpha(n2, m2):+.2f}")

    say("\n=== E. Best of the family of state rules under the placebo (19 event sets x 3 holds)")
    S = d4_state.event_sets(rows)
    obs_alpha_t, sh_alpha_all, obs_sh, sh_sh_all, names = [], [], [], [], []
    for name, (tt, sg) in S.items():
        ee = M.idx(tt // 60) + 1
        for W in (240, 1440, 2880):
            o, sn, sa, ss = D.state_report(M, ee, sg, W, i0, i1, arrays=True)
            names.append(f"{name} {W}m")
            z = (D._alpha(*D.state_daily(M, ee, sg, W, i0, i1)[0:3:2]) - sa.mean()) / sa.std(ddof=1)
            obs_alpha_t.append(z)
            sh_alpha_all.append((sa - sa.mean()) / sa.std(ddof=1))
            obs_sh.append(o["sharpe_net"]); sh_sh_all.append(ss)
    obs_alpha_t = np.array(obs_alpha_t); sh_alpha_all = np.array(sh_alpha_all)
    best = np.argmax(obs_alpha_t)
    fam_max = sh_alpha_all.max(axis=0)
    say(f"   largest standardised alpha in the family: {obs_alpha_t[best]:+.2f} ({names[best]}); placebo best-of-family: median {np.median(fam_max):+.2f}, "
        f"95th pct {np.quantile(fam_max, 0.95):+.2f}, max {fam_max.max():+.2f}; share of shifts at least as high {(1 + np.sum(fam_max >= obs_alpha_t[best])) / (len(fam_max) + 1):.3f}")
    order = np.argsort(-obs_alpha_t)[:8]
    for i in order:
        say(f"      {names[i]:<58s} standardised alpha {obs_alpha_t[i]:+.2f}, Sharpe {obs_sh[i]:+.2f}")
    with open(os.path.join(C.OUT, "d", "stable_robust.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
