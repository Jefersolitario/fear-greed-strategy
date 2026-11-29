"""Shared machinery of the filter search. DISCOVERY ONLY: it refuses any event from 2025-01-01 on, and never returns
a price change that ends on or after that date.

A cell = one subset of events x one clock x one hold. For every cell: number of trades, mean copy-signed return (bps),
day-clustered t, mean by year. The best cells are compared with the best of the same family when every event is moved
by a whole number of days (the placebo keeps the time of day, the clustering and the number of cells tried).
"""
from __future__ import annotations

import os
import time

import numpy as np

import p1_event_study as P
import wa_common as C

HOLDS = (5, 15, 60, 240, 1440)


class Search:
    def __init__(self, t, d, holds=HOLDS, min_n=80, minutes=None):
        self.t = np.asarray(t, np.int64)
        self.d = np.asarray(d, float)
        if len(self.t) and self.t.max() >= P.SPLIT:
            raise SystemExit("an event from 2025 on reached the discovery search")
        self.M = minutes or P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
        self.cut = int(self.M.idx(P.SPLIT // 60))
        self.n = len(self.t)
        self.day = self.t // 86400
        self.year = np.array([time.gmtime(int(x)).tm_year for x in self.t])
        self.holds, self.min_n = holds, min_n
        self.entry: dict[str, np.ndarray] = {}
        self.RET: dict[tuple[str, int], np.ndarray] = {}
        self.masks: dict[str, np.ndarray] = {}
        self.sign: dict[str, np.ndarray] = {}
        self.cells: list[dict] = []
        self.add_clock("alert", self.t.astype(float))

    # ---- clocks and returns ----
    def add_clock(self, name, ts, lag_s=0):
        """Entry at the first minute boundary after ts + lag_s (ts in epoch seconds, NaN = not available)."""
        ts = np.asarray(ts, float)
        e = np.full(self.n, -10 ** 9, np.int64)
        ok = np.isfinite(ts)
        e[ok] = self.M.idx((ts[ok] + lag_s).astype(np.int64) // 60) + 1
        self.entry[name] = e

    def ret(self, e, sign, H):
        ok = (e >= 0) & (e + H < self.cut)                     # nothing from 2025 on is read
        y = np.full(len(e), np.nan)
        y[ok] = sign[ok] * self.M.ret(e[ok], e[ok] + H)
        return y

    def past(self, minutes, clock="alert", skip=0):
        """Bitcoin's change over the `minutes` before the entry minute of the clock, unsigned (bps)."""
        e = self.entry[clock]
        ok = e - minutes - skip >= 0
        y = np.full(self.n, np.nan)
        y[ok] = self.M.ret(e[ok] - minutes - skip, e[ok] - skip)
        return y

    # ---- cells ----
    def add(self, key, mask, sign=None):
        mask = np.nan_to_num(np.asarray(mask, float), nan=0.0).astype(bool)
        if mask.sum() >= self.min_n:
            self.masks[key] = mask
            self.sign[key] = self.d if sign is None else np.asarray(sign, float)

    def run(self, clocks=None):
        clocks = clocks or list(self.entry)
        self.cells = []
        for key, m in self.masks.items():
            for c in clocks:
                e = self.entry[c][m]
                for H in self.holds:
                    y = self.ret(e, self.sign[key][m], H)
                    ok = np.isfinite(y)
                    if ok.sum() < self.min_n:
                        continue
                    yr = self.year[m]
                    self.cells.append({"cell": key, "clock": c, "H": H, "n": int(ok.sum()), "days": int(len(np.unique(self.day[m][ok]))),
                                       "mean": float(y[ok].mean()), "t": P.day_t(y, self.day[m]),
                                       "win": float(np.mean(y[ok] > 0)),
                                       **{f"mean_{k}": (float(np.nanmean(y[yr == k])) if np.isfinite(y[yr == k]).any() else float("nan")) for k in (2023, 2024)}})
        return self.cells

    def family_placebo(self, cells=None, shifts=P.SHIFTS):
        """For every shift: the best t, the worst t and the best mean over the same cells with the events moved by whole days."""
        cells = self.cells if cells is None else cells
        mx_t, mn_t, mx_m = [], [], []
        for k in shifts:
            ts, ms = [], []
            for c in cells:
                m = self.masks[c["cell"]]
                y = self.ret(self.entry[c["clock"]][m] + k * 1440, self.sign[c["cell"]][m], c["H"])
                if np.isfinite(y).sum() >= self.min_n // 2:
                    ts.append(P.day_t(y, self.day[m] + k))
                    ms.append(np.nanmean(y))
            ts = np.array(ts)[np.isfinite(ts)]
            if len(ts):
                mx_t.append(ts.max()); mn_t.append(ts.min()); mx_m.append(np.max(ms))
        return np.array(mx_t), np.array(mn_t), np.array(mx_m)

    def cell_placebo(self, c, shifts=P.SHIFTS):
        """Share of day shifts whose mean is at least the observed one, for a single cell."""
        m = self.masks[c["cell"]]
        sh = []
        for k in shifts:
            y = self.ret(self.entry[c["clock"]][m] + k * 1440, self.sign[c["cell"]][m], c["H"])
            if np.isfinite(y).sum() >= self.min_n // 2:
                sh.append(np.nanmean(y))
        sh = np.array(sh)
        return float((1 + np.sum(sh >= c["mean"])) / (len(sh) + 1)), float(sh.mean()), float(sh.std(ddof=1))


def report_family(S: Search, label, say, cells=None):
    cells = S.cells if cells is None else cells
    ok = [c for c in cells if np.isfinite(c["t"])]
    if not ok:
        say(f"{label}: no cell with enough trades")
        return
    obs_t = np.array([c["t"] for c in ok]); obs_m = np.array([c["mean"] for c in ok])
    mx_t, mn_t, mx_m = S.family_placebo(ok)
    say(f"{label}: {len(ok)} cells. best t {obs_t.max():+.2f} | placebo best-of-family: median {np.median(mx_t):+.2f}, 95th pct {np.quantile(mx_t, 0.95):+.2f}, "
        f"share of shifts at least as high {np.mean(mx_t >= obs_t.max()):.2f}")
    say(f"{label}: worst t {obs_t.min():+.2f} | placebo worst-of-family: median {np.median(mn_t):+.2f}, 5th pct {np.quantile(mn_t, 0.05):+.2f}, "
        f"share at least as low {np.mean(mn_t <= obs_t.min()):.2f}")
    say(f"{label}: best mean {obs_m.max():+.1f} bps | placebo best-of-family mean: median {np.median(mx_m):+.1f}, 95th pct {np.quantile(mx_m, 0.95):+.1f}, "
        f"share at least as high {np.mean(mx_m >= obs_m.max()):.2f}")


def show(say, title, sel, k=25, width=84):
    say(f"\n=== {title}")
    say(f"{'cell':<{width}s} {'clock':<9s} {'hold':>6s} {'n':>5s} {'days':>5s} {'mean':>7s} {'net':>7s} {'t':>6s} {'win':>5s} {'2023':>7s} {'2024':>7s}")
    for c in sel[:k]:
        say(f"{c['cell'][:width]:<{width}s} {c['clock']:<9s} {c['H']:>5d}m {c['n']:>5d} {c['days']:>5d} {c['mean']:>+7.2f} {c['mean'] - C.ROUND_TRIP_BPS:>+7.2f} "
            f"{c['t']:>+6.2f} {c['win']:>5.2f} {c['mean_2023']:>+7.2f} {c['mean_2024']:>+7.2f}")


def candidates(cells, t_min=2.5):
    """Cells that would be worth locking: gross mean above the cost, t at least t_min, same sign in both years."""
    return sorted([c for c in cells if np.isfinite(c["t"]) and c["mean"] > C.ROUND_TRIP_BPS and c["t"] >= t_min
                   and c["mean_2023"] > 0 and c["mean_2024"] > 0], key=lambda c: -c["t"])


# ---------------------------------------------------------------------------------------------------------------------
# State rules: hold a position for W minutes after the last qualifying alert (alerts inside the window extend it,
# they do not add to it). This is how a multi-hour rule would be traded, and it has no overlapping trades.
# ---------------------------------------------------------------------------------------------------------------------
def state_daily(M, entry, sign, W, i0, i1, cost_side_bps=C.ROUND_TRIP_BPS / 2):
    """Daily net PnL (bps of notional) of the state rule between minute indexes i0 (inclusive) and i1 (exclusive).

    entry: minute index at which each alert can first be traded; sign: +1 long, -1 short (a later alert of the other
    sign flips the position). Returns (daily net, daily gross, daily market return, share of minutes in a position,
    number of position changes)."""
    n = i1 - i0
    pos = np.zeros(n + 1, np.int8)
    order = np.argsort(entry, kind="stable")
    e = np.asarray(entry)[order] - i0
    s = np.asarray(sign)[order].astype(np.int8)
    ok = (e + W > 0) & (e < n)                          # an alert shortly before the window still holds a position inside it
    for a, sg in zip(e[ok], s[ok]):                      # later alerts overwrite: last signal wins
        pos[max(a, 0):min(a + W, n)] = sg
    pos = pos[:n]
    r = np.diff(M.lo[i0:i1 + 1]) * 1e4 if i1 + 1 <= M.n else np.concatenate([np.diff(M.lo[i0:i1]) * 1e4, [0.0]])
    r = r[:n]
    gross = pos[:len(r)] * r
    chg = np.abs(np.diff(np.concatenate([[0], pos, [0]]).astype(np.int16)))        # 1 per entry or exit, 2 per flip
    cost = chg[:-1][:len(r)] * cost_side_bps
    cost[-1] += chg[-1] * cost_side_bps
    m0 = (M.start_ms // C.MIN + i0)                                               # epoch minute of i0
    day = (m0 + np.arange(len(r))) // 1440
    d0 = day[0]
    nd = int(day[-1] - d0 + 1)
    net_d = np.bincount(day - d0, weights=gross - cost, minlength=nd)
    gross_d = np.bincount(day - d0, weights=gross, minlength=nd)
    mkt_d = np.bincount(day - d0, weights=r, minlength=nd)
    return net_d, gross_d, mkt_d, float(np.mean(pos != 0)), int(chg.sum())


def sharpe(x):
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(365)) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def alpha_beta(net_d, mkt_d):
    """Daily alpha (bps) and its t, after removing the part explained by the market's own daily return (Newey-West, 5 lags)."""
    import statsmodels.api as sm
    X = sm.add_constant(np.asarray(mkt_d, float))
    fit = sm.OLS(np.asarray(net_d, float), X).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
    return float(fit.params[0]), float(fit.tvalues[0]), float(fit.params[1])


def _alpha(n, m):
    b = np.cov(n, m)[0, 1] / np.var(m, ddof=1)
    return float(n.mean() - b * m.mean())


def state_report(M, entry, sign, W, i0, i1, shifts=P.SHIFTS, arrays=False):
    """The state rule and its circular day-shift placebo (alerts moved by whole days, wrapping round the period, so
    the number of alerts and the time in the market stay the same). Returns a dict of plain numbers; with
    arrays=True also the per-shift net PnL a day, alpha a day and Sharpe."""
    net, gross, mkt, share, chg = state_daily(M, entry, sign, W, i0, i1)
    a, ta, b = alpha_beta(net, mkt)
    t_net = float(net.mean() / (net.std(ddof=1) / np.sqrt(len(net))))
    obs = {"days": len(net), "in_market": share, "changes": chg, "net_bps_day": float(net.mean()), "t_net": t_net, "gross_bps_day": float(gross.mean()),
           "sharpe_net": sharpe(net), "sharpe_gross": sharpe(gross), "sharpe_hold": sharpe(mkt), "mkt_bps_day": float(mkt.mean()),
           "alpha_bps_day": a, "alpha_t": ta, "beta": b,
           "total_net_pct": float(net.sum() / 100), "total_hold_pct": float(mkt.sum() / 100)}
    span = ((i1 - i0) // 1440) * 1440                                   # whole days, so the wrap keeps the time of day
    sh_net, sh_alpha, sh_sharpe = [], [], []
    for k in shifts:
        n2, _, m2, _, _ = state_daily(M, (np.asarray(entry) - i0 + k * 1440) % span + i0, sign, W, i0, i1)
        sh_net.append(n2.mean())
        sh_alpha.append(_alpha(n2, m2))
        sh_sharpe.append(sharpe(n2))
    sh_net, sh_alpha, sh_sharpe = np.array(sh_net), np.array(sh_alpha), np.array(sh_sharpe)
    obs["placebo_p_net"] = float((1 + np.sum(sh_net >= obs["net_bps_day"])) / (len(sh_net) + 1))
    obs["placebo_p_alpha"] = float((1 + np.sum(sh_alpha >= _alpha(net, mkt))) / (len(sh_alpha) + 1))
    obs["placebo_net_mean"] = float(sh_net.mean())
    obs["placebo_net_sd"] = float(sh_net.std(ddof=1))
    obs["placebo_alpha_mean"] = float(sh_alpha.mean())
    obs["placebo_sharpe_max"] = float(sh_sharpe.max())
    if arrays:
        return obs, sh_net, sh_alpha, sh_sharpe
    return obs
