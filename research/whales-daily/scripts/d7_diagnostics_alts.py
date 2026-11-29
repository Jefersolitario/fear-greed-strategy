"""Post-hoc diagnostics for the altcoin extension. They explain results and add no test.
usage: python -I d7_diagnostics_alts.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta, date
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import SEED, HORIZONS, N_PLACEBO, COST, NOTIONAL
from config_alts import *
from stats import sharpe, max_drawdown, rng_for
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_float_precision(3)
data, res = Path(sys.argv[1]), Path(sys.argv[2]); alts = data / "alts"


def target(ev, H):
    tp = np.zeros(len(ev)); last, age = 0, 10 ** 9
    for i, e in enumerate(ev):
        if e != 0: last, age = e, 0
        else: age += 1
        tp[i] = last if age < H else 0
    return tp


def book(h, r, cost=COST):
    nxt = np.r_[h[1:], 0.0]; tc = cost * np.abs(nxt - h); tc[0] += cost * abs(h[0])
    return NOTIONAL * (h * r - tc), tc


def load(a, sample, first, last=LAST):
    P = pl.read_parquet(alts / f"{a}_panel_{sample}.parquet")
    px = pl.read_parquet(alts / f"{a}_price.parquet"); pd_ = dict(zip(px["date"].to_list(), px["close"].to_numpy()))
    first = max(first, px["date"].min())
    cal = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    pos = {d: i for i, d in enumerate(cal)}
    ev = {c: np.zeros(len(cal)) for c in COHORTS_ALT}
    for row in P.select("date", *[f"ev_{c}" for c in COHORTS_ALT]).iter_rows(named=True):
        i = pos.get(row["date"])
        if i is not None:
            for c in COHORTS_ALT: ev[c][i] = row[f"ev_{c}"]
    ret = np.array([pd_[d + timedelta(days=2)] / pd_[d + timedelta(days=1)] - 1 for d in cal])
    return cal, ev, ret


Vd = {a: load(a, "V", V_FIRST) for a in ASSETS}
cal = Vd[ASSETS[0]][0]; held_days = np.array([d + timedelta(days=2) for d in cal]); n = len(cal)

print("=== E1. Best-of-30 check for the portfolio rules (one common shift for every rule and asset; 2,000 shifts)")
rules = [(c, H, m) for c in COHORTS_ALT for H in HORIZONS for m in ("long_short", "long_flat")]
pos, costs = {}, {}
for c, H, m in rules:
    for a in ASSETS:
        tp = target(Vd[a][1][c], H); h = tp if m == "long_short" else np.maximum(tp, 0)
        pos[(c, H, m, a)] = h; costs[(c, H, m, a)] = book(h, Vd[a][2])[1]
def port_sharpes(k):
    out = {}
    for c, H, m in rules:
        pnl = sum(NOTIONAL * (np.roll(pos[(c, H, m, a)], k) * Vd[a][2] - np.roll(costs[(c, H, m, a)], k)) for a in ASSETS)
        out[(c, H, m)] = sharpe(pnl)
    return out
obs = port_sharpes(0)
rng = rng_for("E1:best_of_30", SEED); ks = rng.integers(30, n - 30, size=N_PLACEBO)
mx_all, mx_ls, mx_lf = [], [], []
for k in ks:
    s = port_sharpes(int(k))
    mx_all.append(max(s.values())); mx_ls.append(max(v for (c, H, m), v in s.items() if m == "long_short")); mx_lf.append(max(v for (c, H, m), v in s.items() if m == "long_flat"))
best = max(obs, key=obs.get); best_ls = max((k for k in obs if k[2] == "long_short"), key=obs.get)
print("best of 30: %s Sharpe %.3f -> share of shifts whose best-of-30 is at least as high: %.3f" % (best, obs[best], (1 + np.sum(np.array(mx_all) >= obs[best])) / (N_PLACEBO + 1)))
print("best of the 15 long/short: %s Sharpe %.3f -> family p %.3f" % (best_ls, obs[best_ls], (1 + np.sum(np.array(mx_ls) >= obs[best_ls])) / (N_PLACEBO + 1)))
print("best of the 15 long/flat: Sharpe %.3f -> family p %.3f" % (max(v for k, v in obs.items() if k[2] == "long_flat"), (1 + np.sum(np.array(mx_lf) >= max(v for k, v in obs.items() if k[2] == "long_flat"))) / (N_PLACEBO + 1)))
print("placebo best-of-30 Sharpe: median %.2f, 90th pct %.2f, 95th pct %.2f" % (np.median(mx_all), np.quantile(mx_all, 0.9), np.quantile(mx_all, 0.95)))

print("=== E2. The best rule (100 richest addresses, hold 30 days), sample V: where the PnL comes from")
for m in ("long_flat", "long_short"):
    per = {a: book(pos[("top100", 30, m, a)], Vd[a][2])[0] for a in ASSETS}
    tot = sum(per.values())
    print(f"-- {m}: total PnL {tot.sum():.0f} USD on 4,000 notional, Sharpe {sharpe(tot):.2f}, maxDD {max_drawdown(tot):.0f}")
    for label, lo, hi in (("2021-05..2023-05", date(2021, 5, 1), date(2023, 5, 31)), ("2023-06..2025-06", date(2023, 6, 1), date(2025, 12, 31)), ("2021", date(2021, 1, 1), date(2021, 12, 31)), ("2022", date(2022, 1, 1), date(2022, 12, 31)),
                          ("2023", date(2023, 1, 1), date(2023, 12, 31)), ("2024", date(2024, 1, 1), date(2024, 12, 31)), ("2025", date(2025, 1, 1), date(2025, 12, 31)), ("Nov-Dec 2024", date(2024, 11, 1), date(2024, 12, 31))):
        mk = (held_days >= lo) & (held_days <= hi)
        print("   %-18s PnL %7.0f (%5.1f%% of total)  Sharpe %5.2f   buy-and-hold PnL %7.0f" % (label, tot[mk].sum(), 100 * tot[mk].sum() / tot.sum(), sharpe(tot[mk]), sum(NOTIONAL * Vd[a][2][mk].sum() for a in ASSETS)))
    mk = ~((held_days >= date(2024, 11, 1)) & (held_days <= date(2024, 12, 31)))
    print("   without Nov-Dec 2024: Sharpe %.2f, PnL %.0f" % (sharpe(tot[mk]), tot[mk].sum()))
    print("   per asset: " + ", ".join("%s Sharpe %.2f PnL %.0f" % (a, sharpe(per[a]), per[a].sum()) for a in ASSETS))
    print("   leave one out: " + ", ".join("no %s %.2f" % (a, sharpe(tot - per[a])) for a in ASSETS))
    srt = np.sort(tot)[::-1]
    print("   best 20 days carry %.0f%% of the PnL; days in the market (any asset): %.0f%%" % (100 * srt[:20].sum() / tot.sum(), 100 * np.mean(sum(np.abs(pos[('top100', 30, m, a)]) for a in ASSETS) > 0)))

print("=== E3. The same rule before the checked window (last-file data; XRP, DOGE, ADA never revised; ETH restated, shown for completeness)")
for a in ASSETS:
    P = pl.read_parquet(alts / f"{a}_panel_L.parquet")
    first = P.filter(pl.col("rz_d7_p01").is_not_nan() & pl.col("rz_d7_p01").is_not_null())["date"].min()
    calL, evL, retL = load(a, "L", first, date(2021, 5, 5))
    line = []
    for m in ("long_flat", "long_short"):
        tp = target(evL["top100"], 30); h = tp if m == "long_short" else np.maximum(tp, 0)
        pnl, tc = book(h, retL)
        rng = rng_for(f"E3:{a}:{m}", SEED); ks = rng.integers(30, len(h) - 30, size=N_PLACEBO)
        sh = np.array([sharpe(NOTIONAL * (np.roll(h, k) * retL - np.roll(tc, k))) for k in ks])
        line.append("%s Sharpe %5.2f (placebo p %.2f, in market %.0f%%)" % (m, sharpe(pnl), (1 + np.sum(sh >= sharpe(pnl))) / (N_PLACEBO + 1), 100 * np.mean(h != 0)))
    print("   %-4s %s .. 2021-05-07 (%d days): %s | buy-and-hold Sharpe %.2f" % (a, calL[0] + timedelta(days=2), len(calL), "; ".join(line), sharpe(NOTIONAL * retL)))

print("=== E4. Event study, sample V: mean forward return (%) after big up-moves and big down-moves of the 100 richest, per asset")
lpx = {a: dict(zip(*(lambda p: (p["date"].to_list(), np.log(p["close"].to_numpy())))(pl.read_parquet(alts / f"{a}_price.parquet")))) for a in ASSETS}
rows = []
for a in ASSETS:
    for h in HORIZONS:
        y = np.array([100 * (lpx[a][d + timedelta(days=1 + h)] - lpx[a][d + timedelta(days=1)]) for d in cal])
        for c in ("top100", "p1", "p01"):
            ev = Vd[a][1][c]
            rows.append({"asset": a, "cohort": c, "h": h, "n_up": int((ev > 0).sum()), "after_up": y[ev > 0].mean(), "n_down": int((ev < 0).sum()), "after_down": y[ev < 0].mean(), "all_days": y.mean()})
print(pl.DataFrame(rows).filter(pl.col("cohort") == "top100"))
