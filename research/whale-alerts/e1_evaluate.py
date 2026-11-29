"""The one evaluation of the locked rules on 2025-01-01 onwards.

Refuses to run unless LOCKED.md is committed and unchanged, and the caller sets WA_EVAL=1. With --discovery it runs
the same code on 2023-24 instead (allowed at any time; used to check that the code reproduces the discovery numbers).

For a state rule (hold after the last signal): daily net PnL in bps of notional, its t, Sharpe, alpha after removing
the market's own daily return, and the circular day-shift placebo. For an event rule (one trade per alert, fixed hold):
mean gross and net return per trade, day-clustered t, and the day-shift placebo.

Grade, fixed before the run (LOCKED.md): PASS = net mean > 0, t >= 2.6, placebo p <= 0.05. SUPPORTED = net mean > 0,
placebo p <= 0.05, t >= 1.65. Otherwise FAIL.
Writes out/e/evaluation.json and out/e/evaluation.txt (or out/e/discovery_check.txt).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np

import dsearch as D
import p1_event_study as P
import rules
import wa_common as C

T_PASS, T_SUPPORTED, P_MAX = 2.6, 1.65, 0.05
lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    lines.append(s)


def locked_is_committed():
    here = os.path.dirname(os.path.abspath(__file__))
    if not os.path.exists(os.path.join(here, "LOCKED.md")):
        return False
    log = subprocess.run(["git", "-C", here, "log", "--oneline", "--", "LOCKED.md"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", here, "status", "--porcelain", "--", "LOCKED.md", "rules.py", "dsearch.py", "e1_evaluate.py", "d6_stable_variants.py", "d1_features.py"],
                           capture_output=True, text=True).stdout.strip()
    return bool(log) and not dirty


def grade(net_mean, t, p):
    if net_mean > 0 and p <= P_MAX and t >= T_PASS:
        return "PASS"
    if net_mean > 0 and p <= P_MAX and t >= T_SUPPORTED:
        return "SUPPORTED"
    return "FAIL"


def year_of_days(M, lo, n_days):
    import datetime as dt
    d0 = (M.start_ms // C.MIN + lo) // 1440
    return np.array([dt.date.fromordinal(719163 + int(d0 + k)).year for k in range(n_days)])


def eval_state(M, r, lo, hi):
    o, sh_net, sh_alpha, sh_sharpe = D.state_report(M, r["entry"], r["sign"], r["hold"], lo, hi, arrays=True)
    net, gross, mkt, share, chg = D.state_daily(M, r["entry"], r["sign"], r["hold"], lo, hi)
    yrs = year_of_days(M, lo, len(net))
    o["by_year"] = {int(y): {"net_bps_day": float(net[yrs == y].mean()), "sharpe": D.sharpe(net[yrs == y]), "hold_bps_day": float(mkt[yrs == y].mean()),
                             "alpha_bps_day": D._alpha(net[yrs == y], mkt[yrs == y])} for y in sorted(set(yrs))}
    cum = np.cumsum(net)
    o["max_drawdown_pct"] = float(np.max(np.maximum.accumulate(cum) - cum) / 100)
    o["round_trips"] = chg // 2
    o["grade"] = grade(o["net_bps_day"], o["t_net"], max(o["placebo_p_net"], o["placebo_p_alpha"]))
    o["daily_net"] = [round(float(x), 2) for x in net]
    o["daily_mkt"] = [round(float(x), 2) for x in mkt]
    return o


def eval_event(M, r, lo, hi):
    e, s, H = r["entry"], r["sign"], r["hold"]
    m = (e >= lo) & (e + H < hi)
    e, s, tt = e[m], s[m], r["t"][m]
    y = s * M.ret(e, e + H)
    day = tt // 86400
    net = y - C.ROUND_TRIP_BPS
    sh = []
    for k in P.SHIFTS:
        ek = e + k * 1440
        ok = (ek >= lo) & (ek + H < hi)
        if ok.sum() >= max(20, len(e) // 2):
            sh.append(np.nanmean(s[ok] * M.ret(ek[ok], ek[ok] + H)))
    sh = np.array(sh)
    yrs = np.array([int(np.datetime64(int(x), "s").astype("datetime64[Y]").astype(int) + 1970) for x in tt])
    o = {"n": int(np.isfinite(y).sum()), "days": int(len(np.unique(day))), "gross_bps": float(np.nanmean(y)), "net_bps": float(np.nanmean(net)),
         "t_gross": P.day_t(y, day), "t_net": P.day_t(net, day), "win": float(np.nanmean(y > 0)),
         "placebo_p": float((1 + np.sum(sh >= np.nanmean(y))) / (len(sh) + 1)), "placebo_mean": float(sh.mean()), "placebo_sd": float(sh.std(ddof=1)),
         "by_year": {int(k): {"n": int((yrs == k).sum()), "gross_bps": float(np.nanmean(y[yrs == k]))} for k in sorted(set(yrs))}}
    o["grade"] = grade(o["net_bps"], o["t_net"], o["placebo_p"])
    return o


def main():
    discovery = "--discovery" in sys.argv
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    i0, i1 = int(M.idx(C.START.timestamp() // 60)), int(M.idx(P.SPLIT // 60))
    if discovery:
        lo, hi, label = i0, i1, "DISCOVERY CHECK, 2023-01-01 to 2024-12-31"
    else:
        if os.environ.get("WA_EVAL") != "1" or not locked_is_committed():
            raise SystemExit("refused: the evaluation needs LOCKED.md committed, the rule code unchanged since, and WA_EVAL=1")
        lo = i1
        hi = lo + ((M.n - 1 - lo) // 1440) * 1440
        label = "EVALUATION, 2025-01-01 to the end of the price data"
    os.makedirs(os.path.join(C.OUT, "e"), exist_ok=True)
    R = rules.locked_rules(M)
    mkt = np.diff(M.lo[lo:hi + 1:1440]) * 1e4
    say(f"=== {label}: {(hi - lo) // 1440} days. Holding Bitcoin throughout: {mkt.sum() / 100:+.1f}% (log), {mkt.mean():+.2f} bps a day, Sharpe {D.sharpe(mkt):+.2f}")
    out = {"label": label, "days": (hi - lo) // 1440, "hold_total_pct": float(mkt.sum() / 100), "hold_sharpe": D.sharpe(mkt), "rules": {}}
    for name, r in R.items():
        if r["kind"] == "state":
            o = eval_state(M, r, lo, hi)
            say(f"\n{name}\n   in the market {o['in_market']:.2f} of the time, {o['round_trips']} round trips\n"
                f"   net {o['net_bps_day']:+.2f} bps a day (t {o['t_net']:+.2f}), Sharpe {o['sharpe_net']:+.2f}, total {o['total_net_pct']:+.1f}% against {o['total_hold_pct']:+.1f}% for holding; "
                f"max drawdown {o['max_drawdown_pct']:.1f}%\n"
                f"   alpha {o['alpha_bps_day']:+.2f} bps a day (t {o['alpha_t']:+.2f}), beta {o['beta']:.2f}\n"
                f"   placebo: share of day shifts with net at least as high {o['placebo_p_net']:.3f}, with alpha at least as high {o['placebo_p_alpha']:.3f} "
                f"(shifted rules average {o['placebo_net_mean']:+.2f} bps a day, sd {o['placebo_net_sd']:.2f}; best shifted Sharpe {o['placebo_sharpe_max']:+.2f})\n"
                f"   by year: " + "; ".join(f"{y}: net {v['net_bps_day']:+.2f}, Sharpe {v['sharpe']:+.2f}, alpha {v['alpha_bps_day']:+.2f}, holding {v['hold_bps_day']:+.2f}" for y, v in o["by_year"].items())
                + f"\n   GRADE: {o['grade']}")
        else:
            o = eval_event(M, r, lo, hi)
            say(f"\n{name}\n   {o['n']} trades on {o['days']} days; gross {o['gross_bps']:+.2f} bps a trade (t {o['t_gross']:+.2f}), net of 14 bps {o['net_bps']:+.2f} (t {o['t_net']:+.2f}); wins {o['win']:.0%}\n"
                f"   placebo: share of day shifts with a gross mean at least as high {o['placebo_p']:.3f} (shifted mean {o['placebo_mean']:+.2f}, sd {o['placebo_sd']:.2f})\n"
                f"   by year: " + "; ".join(f"{y}: n {v['n']}, gross {v['gross_bps']:+.2f}" for y, v in o["by_year"].items()) + f"\n   GRADE: {o['grade']}")
        out["rules"][name] = o
    tag = "discovery_check" if discovery else "evaluation"
    with open(os.path.join(C.OUT, "e", f"{tag}.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(C.OUT, "e", f"{tag}.json"), "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
