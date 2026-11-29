"""Part 1: the event study fixed in PRESPEC.md. Runs offline on the committed outputs of stages 1 to 3.

usage: python p1_event_study.py [path/to/btc_triggers.csv.gz]
Writes out/p1/summary.json, tables.md, family_p.csv, cells.csv, event_level.csv.gz.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

import wa_common as C

H_MIN = (1, 5, 15, 60, 240, 1440)
HOLDS = (5, 15, 60)
SHIFTS = [k for k in range(-60, 61) if k != 0]
SPLIT = int(dt.datetime(2025, 1, 1, tzinfo=C.UTC).timestamp())
CI = "coinbase institutional"
SEC_PRE = ((-600, 0), (-300, 0), (-60, 0), (-10, 0))
SEC_POST = ((0, 5), (5, 10), (5, 15), (5, 30), (5, 60), (5, 120), (5, 300), (5, 600))


def load_alerts(path):
    rows = {}
    with gzip.open(path, "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] != "BTC":
                continue
            t = int(C.parse_utc(r["utc"]).timestamp())
            if t < int(C.START.timestamp()):
                continue
            rows[int(r["id"])] = {"id": int(r["id"]), "t": t, "kind": r["kind"], "dir": int(r["dir"]), "usd": float(r["usd"]),
                                  "amount": float(r["amount"]), "src": r["src"], "dst": r["dst"]}
    return [rows[k] for k in sorted(rows)]


class Minutes:
    def __init__(self, path):
        self.start_ms, self.open = C.load_minutes(path)
        self.n = len(self.open)
        self.lo = np.log(self.open)

    def idx(self, minute):                     # minute = epoch seconds // 60
        return np.asarray(minute, np.int64) - self.start_ms // C.MIN

    def ret(self, i_from, i_to):
        """10,000 x ln(open[i_to] / open[i_from]); NaN outside the data."""
        i_from, i_to = np.asarray(i_from), np.asarray(i_to)
        ok = (i_from >= 0) & (i_to >= 0) & (i_from < self.n) & (i_to < self.n)
        out = np.full(i_from.shape, np.nan)
        out[ok] = 1e4 * (self.lo[i_to[ok]] - self.lo[i_from[ok]])
        return out


def day_t(y, day):
    """Mean of the daily sums over its standard error (days with at least one alert)."""
    ok = np.isfinite(y)
    if ok.sum() < 3:
        return float("nan")
    d, inv = np.unique(day[ok], return_inverse=True)
    s = np.bincount(inv, weights=y[ok])
    if len(s) < 3 or s.std(ddof=1) == 0:
        return float("nan")
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s))))


def daily_sharpe(net_bps, day, first_day, last_day):
    """Sharpe of the daily PnL of 1,000 USD trades over every calendar day of the period (zero on days without a trade)."""
    ok = np.isfinite(net_bps)
    n_days = int(last_day - first_day + 1)
    if n_days < 3 or ok.sum() == 0:
        return float("nan")
    pnl = np.bincount((day[ok] - first_day).astype(int), weights=net_bps[ok] * 0.1, minlength=n_days)
    return float(pnl.mean() / pnl.std(ddof=1) * np.sqrt(365)) if pnl.std(ddof=1) > 0 else float("nan")


def bh(p, q=0.10):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.minimum.accumulate((p[order] * len(p) / (np.arange(len(p)) + 1))[::-1])[::-1]
    out = np.empty(len(p))
    out[order] = np.minimum(adj, 1.0)
    return out <= q, out


def placebo(M, entry, sign, H, stat=np.nanmean):
    """Observed statistic of sign x return, and the same with every alert moved by k whole days, k in SHIFTS."""
    obs = stat(sign * M.ret(entry, entry + H))
    sh = np.array([stat(sign * M.ret(entry + k * 1440, entry + k * 1440 + H)) for k in SHIFTS])
    sh = sh[np.isfinite(sh)]
    p = (1 + np.sum(np.abs(sh) >= abs(obs))) / (len(sh) + 1)
    return float(obs), float(p), float(sh.mean()), float(sh.std(ddof=1))


def fmt(x, nd=2):
    return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def main():
    trig_path = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("WA_TRIGGERS", "")
    os.makedirs(os.path.join(C.OUT, "p1"), exist_ok=True)
    A = load_alerts(os.path.join(C.OUT, "s1", "alerts.csv.gz"))
    M = Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    t = np.array([a["t"] for a in A], np.int64)
    d = np.array([a["dir"] for a in A], float)
    usd = np.array([a["usd"] for a in A])
    kind = np.array([a["kind"] for a in A])
    ci = np.array([CI in (a["src"], a["dst"]) for a in A])
    day = t // 86400
    sel = t < SPLIT
    directional = d != 0
    m0 = M.idx(t // 60)
    entry = m0 + 1
    summary = {"utc": C.now_iso(), "n_btc_alerts": len(A), "first_alert": C.parse_utc(dt.datetime.fromtimestamp(int(t.min()), C.UTC).isoformat()).isoformat(),
               "last_alert": dt.datetime.fromtimestamp(int(t.max()), C.UTC).isoformat(), "round_trip_bps": C.ROUND_TRIP_BPS,
               "minute_data": {"start": dt.datetime.fromtimestamp(M.start_ms / 1000, C.UTC).isoformat(), "minutes": M.n}}
    L = []       # lines of tables.md

    # ---- census ----
    census = {k: int((kind == k).sum()) for k in ("to_exchange", "from_exchange", "inter_exchange", "unlabelled")}
    by_year = {}
    for y in range(2023, 2027):
        a, b = int(dt.datetime(y, 1, 1, tzinfo=C.UTC).timestamp()), int(dt.datetime(y + 1, 1, 1, tzinfo=C.UTC).timestamp())
        m = (t >= a) & (t < b)
        by_year[y] = {"alerts": int(m.sum()), "directional": int((m & directional).sum()), "to_exchange": int((m & (d < 0)).sum()),
                      "from_exchange": int((m & (d > 0)).sum()), "usd_bn": float(usd[m].sum() / 1e9)}
    med_usd = float(np.median(usd[directional & sel])) if (directional & sel).any() else float("nan")
    summary |= {"census": census, "by_year": by_year, "directional": int(directional.sum()), "directional_with_ci": int((directional & ci).sum()),
                "median_usd_selection": med_usd, "alert_days": int(len(np.unique(day[directional]))),
                "usd_bn_directional": float(usd[directional].sum() / 1e9)}
    L += ["## Alerts", "", f"Bitcoin alerts since 2023-01-01: {len(A)} ({summary['first_alert'][:10]} to {summary['last_alert'][:10]}). "
          f"Directional: {int(directional.sum())} on {summary['alert_days']} days "
          f"(to an exchange {census['to_exchange']}, from an exchange {census['from_exchange']}); "
          f"no direction: {census['unlabelled']} unlabelled, {census['inter_exchange']} between exchanges. "
          f"Coinbase Institutional is a party to {int((directional & ci).sum())} of the directional alerts.", "",
          "| Year | Alerts | To exchange | From exchange | USD bn |", "|---|---|---|---|---|"]
    L += [f"| {y} | {v['alerts']} | {v['to_exchange']} | {v['from_exchange']} | {v['usd_bn']:.0f} |" for y, v in by_year.items()]

    # ---- family P ----
    rows_p = []
    for H in H_MIN:
        y = d * M.ret(entry, entry + H)
        yd = y[directional]
        obs, p, pm, ps = placebo(M, entry[directional], d[directional], H)
        rows_p.append({"H_min": H, "n": int(np.isfinite(yd).sum()), "mean_bps": obs, "median_bps": float(np.nanmedian(yd)),
                       "share_positive": float(np.nanmean(yd > 0)), "t_day": day_t(yd, day[directional]), "p_placebo": p,
                       "placebo_mean": pm, "placebo_sd": ps,
                       "mean_selection": float(np.nanmean(y[directional & sel])), "mean_evaluation": float(np.nanmean(y[directional & ~sel])),
                       "t_day_selection": day_t(y[directional & sel], day[directional & sel]),
                       "t_day_evaluation": day_t(y[directional & ~sel], day[directional & ~sel])})
    rej, q = bh([r["p_placebo"] for r in rows_p])
    for r, a, b in zip(rows_p, rej, q):
        r |= {"q_bh": float(b), "bh_reject": bool(a)}
    summary["family_p"] = rows_p
    with open(os.path.join(C.OUT, "p1", "family_p.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_p[0]))
        w.writeheader()
        w.writerows(rows_p)
    L += ["", "## Family P: copy-signed return of all directional alerts, minute clock (bps)", "",
          "| Hold | n | Mean | Median | Share above 0 | t by day | Placebo p | q | Mean 2023-24 | Mean 2025-26 |", "|---|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['H_min']} min | {r['n']} | {r['mean_bps']:+.2f} | {r['median_bps']:+.2f} | {100 * r['share_positive']:.1f}% | {fmt(r['t_day'])} | "
          f"{r['p_placebo']:.3f} | {r['q_bh']:.3f} | {r['mean_selection']:+.2f} | {r['mean_evaluation']:+.2f} |" for r in rows_p]

    # ---- before the alert ----
    pre = {}
    for k in (10, 60):
        y = d * M.ret(m0 - k, m0)
        pre[k] = {"mean_bps": float(np.nanmean(y[directional])), "t_day": day_t(y[directional], day[directional]),
                  "to_exchange_raw": float(np.nanmean(M.ret(m0 - k, m0)[d < 0])), "from_exchange_raw": float(np.nanmean(M.ret(m0 - k, m0)[d > 0]))}
    summary["pre_alert_minutes"] = pre
    L += ["", "## Before the alert (minute clock)", "", "| Window ending at the alert minute | Copy-signed mean (bps) | t by day | Raw return, to exchange | Raw return, from exchange |",
          "|---|---|---|---|---|"]
    L += [f"| {k} min | {v['mean_bps']:+.2f} | {fmt(v['t_day'])} | {v['to_exchange_raw']:+.2f} | {v['from_exchange_raw']:+.2f} |" for k, v in pre.items()]

    # ---- family S ----
    groups = {"to_exchange": d < 0, "from_exchange": d > 0, "without_coinbase_institutional": directional & ~ci,
              "size_at_or_above_median": directional & (usd >= med_usd)}
    rows_s = []
    for name, m in groups.items():
        for H in H_MIN:
            if m.sum() < 30:
                continue
            obs, p, pm, ps = placebo(M, entry[m], d[m], H)
            y = d[m] * M.ret(entry[m], entry[m] + H)
            rows_s.append({"group": name, "H_min": H, "n": int(np.isfinite(y).sum()), "mean_bps": obs, "t_day": day_t(y, day[m]), "p_placebo": p,
                           "mean_selection": float(np.nanmean(y[sel[m]])) if sel[m].any() else float("nan"),
                           "mean_evaluation": float(np.nanmean(y[~sel[m]])) if (~sel[m]).any() else float("nan")})
    for name, m in (("unlabelled", kind == "unlabelled"), ("inter_exchange", kind == "inter_exchange")):
        for H in H_MIN:
            if m.sum() < 30:
                continue
            one = np.ones(int(m.sum()))
            obs, p, pm, ps = placebo(M, entry[m], one, H)
            obs_abs, p_abs, pm_abs, _ = placebo(M, entry[m], one, H, stat=lambda x: np.nanmean(np.abs(x)))
            rows_s.append({"group": name + " (raw return)", "H_min": H, "n": int(m.sum()), "mean_bps": obs, "t_day": day_t(M.ret(entry[m], entry[m] + H), day[m]),
                           "p_placebo": p, "mean_abs_bps": obs_abs, "placebo_mean_abs_bps": pm_abs, "p_placebo_abs": p_abs})
    summary["family_s"] = rows_s
    # absolute move after directional alerts (does anything happen at all?)
    absrows = []
    for H in H_MIN:
        one = np.ones(int(directional.sum()))
        obs_abs, p_abs, pm_abs, _ = placebo(M, entry[directional], one, H, stat=lambda x: np.nanmean(np.abs(x)))
        absrows.append({"H_min": H, "mean_abs_bps": obs_abs, "placebo_mean_abs_bps": pm_abs, "p_placebo": p_abs})
    summary["absolute_move_directional"] = absrows
    L += ["", "## Family S (secondary)", "", "| Group | Hold | n | Mean (bps) | t by day | Placebo p | Mean 2023-24 | Mean 2025-26 |", "|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['group']} | {r['H_min']} min | {r['n']} | {r['mean_bps']:+.2f} | {fmt(r['t_day'])} | {r['p_placebo']:.3f} | {fmt(r.get('mean_selection'))} | {fmt(r.get('mean_evaluation'))} |"
          for r in rows_s]
    L += ["", "Size of the move after directional alerts, whatever its sign (mean absolute return, bps):", "", "| Hold | After alerts | Same clock time on other days | Placebo p |", "|---|---|---|---|"]
    L += [f"| {r['H_min']} min | {r['mean_abs_bps']:.2f} | {r['placebo_mean_abs_bps']:.2f} | {r['p_placebo']:.3f} |" for r in absrows]

    # ---- tradeable cells ----
    cells = {"all_directional": directional, "without_coinbase_institutional": directional & ~ci, "size_at_or_above_median": directional & (usd >= med_usd),
             "to_exchange_only": d < 0, "from_exchange_only": d > 0}
    rows_c = []
    for name, m in cells.items():
        for H in HOLDS:
            y = d * M.ret(entry, entry + H)
            row = {"cell": name, "H_min": H}
            for label, pm_ in (("selection", m & sel), ("evaluation", m & ~sel)):
                if pm_.sum() < 10:
                    continue
                net = y[pm_] - C.ROUND_TRIP_BPS
                obs, p, _, _ = placebo(M, entry[pm_], d[pm_], H)
                row |= {f"n_{label}": int(np.isfinite(net).sum()), f"gross_{label}": float(np.nanmean(y[pm_])), f"net_{label}": float(np.nanmean(net)),
                        f"t_day_net_{label}": day_t(net, day[pm_]), f"p_placebo_gross_{label}": p,
                        f"sharpe_{label}": daily_sharpe(net, day[pm_], day[pm_].min(), day[pm_].max()),
                        f"win_rate_net_{label}": float(np.nanmean(net > 0))}
            rows_c.append(row)
    cand = [r for r in rows_c if "net_selection" in r]
    best = max(cand, key=lambda r: r["net_selection"]) if cand else None
    summary["cells"] = rows_c
    summary["selected_cell"] = best
    keys = sorted({k for r in rows_c for k in r}, key=lambda k: (k not in ("cell", "H_min"), k))
    with open(os.path.join(C.OUT, "p1", "cells.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows_c)
    L += ["", f"## Tradeable cells: every alert one trade, {C.ROUND_TRIP_BPS:.0f} bps a round trip", "",
          "| Cell | Hold | n 2023-24 | Gross | Net | t by day (net) | n 2025-26 | Gross | Net | t by day (net) | Sharpe 2025-26 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {r['cell']} | {r['H_min']} min | {r.get('n_selection', '')} | {fmt(r.get('gross_selection'))} | {fmt(r.get('net_selection'))} | {fmt(r.get('t_day_net_selection'))} | "
          f"{r.get('n_evaluation', '')} | {fmt(r.get('gross_evaluation'))} | {fmt(r.get('net_evaluation'))} | {fmt(r.get('t_day_net_evaluation'))} | {fmt(r.get('sharpe_evaluation'))} |" for r in rows_c]
    if best:
        L += ["", f"Selected on 2023-24 (highest mean net): **{best['cell']}, {best['H_min']} min**: net {fmt(best.get('net_selection'))} bps in selection, "
              f"{fmt(best.get('net_evaluation'))} bps in evaluation (t by day {fmt(best.get('t_day_net_evaluation'))})."]

    # ---- second clock ----
    ev_path = os.path.join(C.OUT, "s2", "btc_event_px_1s.csv.gz")
    sec = {}
    if os.path.exists(ev_path):
        px = {}
        with gzip.open(ev_path, "rt", newline="") as f:
            rd = csv.reader(f)
            next(rd)
            for r in rd:
                px[int(r[0])] = [float(x) if x else np.nan for x in r[2:]]
        col = {o: i for i, o in enumerate(C.OFFSETS)}
        P = np.array([px.get(a["id"], [np.nan] * len(C.OFFSETS)) for a in A])
        have = np.isfinite(P).all(axis=1)

        def r_(a, b):
            return 1e4 * np.log(P[:, col[b]] / P[:, col[a]])

        sec["alerts_with_prices"] = int(have.sum())
        sec["directional_with_prices"] = int((have & directional).sum())
        rows_sec = []
        for a, b in SEC_PRE + SEC_POST:
            raw = r_(a, b)
            row = {"from_s": a, "to_s": b}
            for name, m in (("directional", directional), ("to_exchange", d < 0), ("from_exchange", d > 0)):
                y = (d * raw)[m & have]
                row |= {f"{name}_mean": float(np.mean(y)) if len(y) else float("nan"), f"{name}_t_day": day_t(y, day[m & have]), f"{name}_n": int(len(y))}
            mu = (kind == "unlabelled") & have
            row |= {"unlabelled_raw_mean": float(np.mean(raw[mu])) if mu.any() else float("nan"),
                    "directional_abs_mean": float(np.mean(np.abs(raw[directional & have]))) if (directional & have).any() else float("nan"),
                    "unlabelled_abs_mean": float(np.mean(np.abs(raw[mu]))) if mu.any() else float("nan")}
            for label, pm_ in (("selection", sel), ("evaluation", ~sel)):
                y = (d * raw)[directional & have & pm_]
                row[f"directional_mean_{label}"] = float(np.mean(y)) if len(y) else float("nan")
            rows_sec.append(row)
        sec["windows"] = rows_sec
        L += ["", f"## Second clock (1-second prices; {sec['directional_with_prices']} directional alerts)", "",
              "| From (s) | To (s) | Copy-signed mean (bps) | t by day | To exchange | From exchange | 2023-24 | 2025-26 | Mean absolute move |", "|---|---|---|---|---|---|---|---|---|"]
        L += [f"| {r['from_s']} | {r['to_s']} | {r['directional_mean']:+.2f} | {fmt(r['directional_t_day'])} | {r['to_exchange_mean']:+.2f} | {r['from_exchange_mean']:+.2f} | "
              f"{r['directional_mean_selection']:+.2f} | {r['directional_mean_evaluation']:+.2f} | {r['directional_abs_mean']:.2f} |" for r in rows_sec]
    summary["second_clock"] = sec

    # ---- fast moves ----
    fast = {}
    if trig_path and os.path.exists(trig_path):
        ts, rs = [], []
        with gzip.open(trig_path, "rt", newline="") as f:
            for r in csv.DictReader(f):
                ts.append(int(r["s_star_ms"]) // 1000)
                rs.append(float(r["r60"]))
        ts, rs = np.array(ts), np.array(rs)
        order = np.argsort(ts)
        ts, rs = ts[order], rs[order]
        span = (t >= ts[0]) & (t <= ts[-1] - 3600)
        m = directional & span
        fast["alerts_in_span"] = int(m.sum())
        rows_f = []
        for w in (5, 15, 60):
            def hit(tt):
                i = np.searchsorted(ts, tt, side="right")
                return (i < len(ts)) & (ts[np.minimum(i, len(ts) - 1)] <= tt + w * 60)
            obs = float(hit(t[m]).mean())
            sh = []
            for k in SHIFTS:
                tk = t[m] + k * 86400
                ok = (tk >= ts[0]) & (tk <= ts[-1] - 3600)
                if ok.sum() > 100:
                    sh.append(float(hit(tk[ok]).mean()))
            sh = np.array(sh)
            i = np.searchsorted(ts, t[m], side="right")
            h = hit(t[m])
            agree = float(np.mean(np.sign(rs[np.minimum(i, len(ts) - 1)][h]) == d[m][h])) if h.any() else float("nan")
            rows_f.append({"window_min": w, "share_followed": obs, "placebo_mean": float(sh.mean()), "p_placebo": float((1 + np.sum(sh >= obs)) / (len(sh) + 1)),
                           "n_followed": int(h.sum()), "share_first_move_in_copy_direction": agree})
        fast["windows"] = rows_f
        L += ["", f"## Fast moves (0.4% or more within 60 s) after directional alerts ({fast['alerts_in_span']} alerts)", "",
              "| Within | Share of alerts followed | Same clock time on other days | Placebo p (one-sided) | First move in the copy direction |", "|---|---|---|---|---|"]
        L += [f"| {r['window_min']} min | {100 * r['share_followed']:.2f}% | {100 * r['placebo_mean']:.2f}% | {r['p_placebo']:.3f} | {fmt(100 * r['share_first_move_in_copy_direction'], 1)}% |" for r in rows_f]
    summary["fast_moves"] = fast

    # ---- block times ----
    bt_path = os.path.join(C.OUT, "s3", "block_times.csv")
    blocks = {}
    if os.path.exists(bt_path):
        delay = []
        with open(bt_path, newline="") as f:
            for r in csv.DictReader(f):
                if r["block_time"]:
                    delay.append(int(C.parse_utc(r["alert_utc"]).timestamp()) - int(r["block_time"]))
        if delay:
            dl = np.array(delay, float)
            blocks = {"n": len(dl), "median_s": float(np.median(dl)), "p10_s": float(np.quantile(dl, 0.1)), "p90_s": float(np.quantile(dl, 0.9)),
                      "share_alert_before_block_time": float(np.mean(dl < 0)), "share_within_5_min": float(np.mean((dl >= 0) & (dl <= 300))),
                      "share_over_30_min": float(np.mean(dl > 1800))}
            L += ["", "## How late is the alert? (post time minus the block's timestamp)", "",
                  f"Sample of {blocks['n']} alerts: median {blocks['median_s']:.0f} s, 10th percentile {blocks['p10_s']:.0f} s, 90th percentile {blocks['p90_s']:.0f} s; "
                  f"{100 * blocks['share_alert_before_block_time']:.1f}% of alerts are stamped before their block (block timestamps are set by miners and can run ahead); "
                  f"{100 * blocks['share_over_30_min']:.1f}% come more than 30 minutes after."]
    summary["block_delay"] = blocks

    # ---- grade ----
    surv = [r for r in rows_p if r["H_min"] in (5, 15, 60) and r["bh_reject"] and r["mean_bps"] > 0]
    both = [r for r in surv if r["mean_selection"] > 0 and r["mean_evaluation"] > 0]
    cell_ok = bool(best and best.get("net_evaluation", -1) > 0 and best.get("t_day_net_evaluation", 0) >= 2)
    both_net = [r for r in rows_c if r.get("net_selection", -1) > 0 and r.get("net_evaluation", -1) > 0]
    grade = "supported" if (both and cell_ok) else ("lead" if (surv or both_net) else "none")
    summary["grade"] = {"grade": grade, "family_p_survivors_copy_direction": len(surv), "of_which_positive_in_both_periods": len(both),
                        "selected_cell_passes": cell_ok, "cells_with_positive_net_in_both_periods": len(both_net),
                        "family_p_survivors_any_sign": int(sum(r["bh_reject"] for r in rows_p))}
    L += ["", f"## Grade: {grade}", "", json.dumps(summary["grade"])]

    # ---- per-alert file for independent checks ----
    with gzip.open(os.path.join(C.OUT, "p1", "event_level.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "t", "kind", "dir", "usd", "coinbase_institutional", "selection"] + [f"ret_{H}m" for H in H_MIN] + ["pre_10m", "pre_60m"])
        R = [M.ret(entry, entry + H) for H in H_MIN] + [M.ret(m0 - 10, m0), M.ret(m0 - 60, m0)]
        for i, a in enumerate(A):
            w.writerow([a["id"], a["t"], a["kind"], a["dir"], f"{a['usd']:.0f}", int(ci[i]), int(sel[i])] + [fmt(float(x[i]), 3) for x in R])
    with open(os.path.join(C.OUT, "p1", "summary.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True, default=float)
    with open(os.path.join(C.OUT, "p1", "tables.md"), "w") as f:
        f.write("# Whale Alert intraday study: tables\n\nGenerated by `p1_event_study.py`. Definitions are in `PRESPEC.md`.\n\n" + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
