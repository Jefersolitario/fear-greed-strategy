"""Post-hoc diagnostics. They explain results; they add no test to the pre-registered families.
usage: python -I c1_diagnostics.py <data_dir> <results_dir>"""
import sys
from datetime import timedelta, date
from pathlib import Path
import numpy as np
import polars as pl
import statsmodels.api as sm
sys.path.insert(0, str(Path(__file__).parent))
from config import *
from stats import nw_slope, sharpe, max_drawdown
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_float_precision(3)
data, res = Path(sys.argv[1]), Path(sys.argv[2])
price = pl.read_parquet(data / "price.parquet").select("date", "close")
A = pl.read_parquet(data / "panel_A.parquet"); B = pl.read_parquet(data / "panel_B.parquet")
lp = dict(zip(price["date"].to_list(), np.log(price["close"].to_numpy())))
def fwd(dates, h, off=1):
    return np.array([(lp[d + timedelta(days=off + h)] - lp[d + timedelta(days=off)]) if (d + timedelta(days=off + h)) in lp and (d + timedelta(days=off)) in lp else np.nan for d in dates])
def past(dates, k, off=1):
    return np.array([(lp[d + timedelta(days=off)] - lp[d + timedelta(days=off - k)]) if (d + timedelta(days=off - k)) in lp and (d + timedelta(days=off)) in lp else np.nan for d in dates])

print("=== D1. Event study, family A: mean forward return (%) after big up-moves, big down-moves and on all days")
rows = []
for sample, first, need_rt in (("V", V_FIRST_SIGNAL_DAY, True), ("L", L_FIRST_SIGNAL_DAY, False)):
    S = A.filter((pl.col("date") >= first) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
    if need_rt:
        S = S.filter(pl.col("rt_ok"))
    dates = S["date"].to_list()
    for h in HORIZONS:
        y = 100 * fwd(dates, h)
        for c in COHORTS:
            ev = S[f"ev_{c}"].to_numpy()
            ok = np.isfinite(y)
            up, dn = y[ok & (ev > 0)], y[ok & (ev < 0)]
            # difference up minus down with a regression on the event direction among event days (non-overlap is not imposed)
            x = ev[ok & (ev != 0)].astype(float); yy = y[ok & (ev != 0)]
            b, t = nw_slope(x, yy, 0)
            rows.append({"sample": sample, "h": h, "cohort": c, "n_up": len(up), "after_up": up.mean(), "n_down": len(dn), "after_down": dn.mean(), "all_days": y[ok].mean(),
                         "up_minus_down": up.mean() - dn.mean(), "t_diff_white": t, "hit_up_pct": 100 * (up > 0).mean(), "hit_down_pct": 100 * (dn < 0).mean()})
ev_tab = pl.DataFrame(rows); ev_tab.write_csv(res / "event_study.csv"); print(ev_tab)

print("=== D2. The biggest one-day moves of the >= 1K BTC cohort (BTC), 2012 to 2025-06")
S = A.filter(pl.col("date") >= L_FIRST_SIGNAL_DAY).with_columns(d_btc_ge1k=(pl.col("share_ge1k").diff() * 0 + 1))  # placeholder
f = pl.read_parquet(data / "audit" / "final_wide.parquet").sort("date").with_columns(d1k=pl.col("SplyAdrBalNtv1K").diff(), d10k=pl.col("SplyAdrBalNtv10K").diff(), d100=pl.col("SplyAdrBalNtv100").diff(), dtop=pl.col("SplyAdrTop100").diff())
f = f.filter(pl.col("date") >= L_FIRST_SIGNAL_DAY)
print(f.sort(pl.col("d1k").abs(), descending=True).select("date", "d1k", "d10k", "d100", "dtop", "TxTfrValAdjNtv").head(12))
q = f.select(pl.col("d1k").abs().quantile(0.5).alias("median_abs"), pl.col("d1k").abs().quantile(0.95).alias("p95_abs"), pl.col("d1k").abs().max().alias("max_abs"), pl.col("TxTfrValAdjNtv").median().alias("median_adj_transfer_btc"))
print(q)
v = f.filter(pl.col("date") >= V_FIRST_SIGNAL_DAY)
print("V window: median |d1k| %.0f BTC, p95 %.0f, max %.0f; share of days where |d ge1k| and |d ge10k| events coincide with opposite band sign:" % (v["d1k"].abs().median(), v["d1k"].abs().quantile(0.95), v["d1k"].abs().max()))
Av = A.filter((pl.col("date") >= V_FIRST_SIGNAL_DAY) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
print("correlation of the signals rz_d1 ge10k vs band1k_10k (V): %.3f ; ge10k vs top100: %.3f ; ge1k vs ge100: %.3f" % (
    np.corrcoef(Av["rz_d1_ge10k"], Av["rz_d1_band1k_10k"])[0, 1], np.corrcoef(Av["rz_d1_ge10k"], Av["rz_d1_top100"])[0, 1], np.corrcoef(Av["rz_d1_ge1k"], Av["rz_d1_ge100"])[0, 1]))
print("events of ge10k that are an event of band1k_10k with the opposite sign on the same day (V): %d of %d" % (
    ((Av["ev_ge10k"] != 0) & (Av["ev_band1k_10k"] == -Av["ev_ge10k"])).sum(), (Av["ev_ge10k"] != 0).sum()))

print("=== D3. Power: smallest slope detectable with 80% power at a nominal 5% (per 1 sd of signal), and what it is as a daily correlation")
for sample, first, need_rt in (("V", V_FIRST_SIGNAL_DAY, True), ("L", L_FIRST_SIGNAL_DAY, False)):
    S = A.filter((pl.col("date") >= first) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
    if need_rt:
        S = S.filter(pl.col("rt_ok"))
    dates = S["date"].to_list(); x = S["rz_d1_ge1k"].to_numpy()
    for h in HORIZONS:
        y = fwd(dates, h); ok = np.isfinite(y) & np.isfinite(x)
        b, t = nw_slope(x[ok], y[ok], h + 5); se = abs(b / t)
        print("  %s h=%2d: se %.3f%% -> detectable %.3f%% per robust-sd (signal sd %.2f, return sd %.2f%%, i.e. correlation %.3f)" % (sample, h, 100 * se, 100 * 2.8 * se, x[ok].std(), 100 * y[ok].std(), 2.8 * se * x[ok].std() / y[ok].std()))

print("=== D4. Family B: is the positive slope more than momentum? Price controls and sub-periods")
Bs = B.filter(pl.col("date") >= L_FIRST_SIGNAL_DAY)
dates = Bs["date"].to_list(); x = Bs["rz"].to_numpy()
m7, m30 = past(dates, 7), past(dates, 30)
rows = []
for label, a, z in (("2012-2026", date(2012, 1, 1), date(2026, 12, 31)), ("2012-2016", date(2012, 1, 1), date(2016, 12, 31)), ("2017-2020", date(2017, 1, 1), date(2020, 12, 31)), ("2021-2026", date(2021, 1, 1), date(2026, 12, 31))):
    for h in HORIZONS:
        y = fwd(dates, h)
        ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(m7) & np.isfinite(m30) & np.array([(d >= a) and (d <= z) for d in dates])
        X0 = sm.add_constant(x[ok]); X1 = sm.add_constant(np.column_stack([x[ok], m7[ok] / m7[ok].std(), m30[ok] / m30[ok].std()]))
        f0 = sm.OLS(y[ok], X0).fit(cov_type="HAC", cov_kwds={"maxlags": h + 5}); f1 = sm.OLS(y[ok], X1).fit(cov_type="HAC", cov_kwds={"maxlags": h + 5})
        r2 = sm.OLS(x[ok], sm.add_constant(np.column_stack([m7[ok], m30[ok]]))).fit().rsquared
        rows.append({"period": label, "h": h, "n": int(ok.sum()), "slope_pct": 100 * f0.params[1], "t": f0.tvalues[1], "slope_pct_ctrl": 100 * f1.params[1], "t_ctrl": f1.tvalues[1], "t_mom30": f1.tvalues[3], "signal_r2_on_momentum": r2})
print(pl.DataFrame(rows))
print("--- reverse rule (post hoc, NOT a pre-registered test): long for H days after an old-coin event, else flat; 10 bps per side")
pr = price.sort("date"); pd_ = pr["date"].to_list(); c = pr["close"].to_numpy(); ret = np.r_[np.nan, c[1:] / c[:-1] - 1]; pidx = {d: i for i, d in enumerate(pd_)}
ev = Bs["ev"].to_numpy()
for H in HORIZONS:
    age = 10 ** 9; tp = np.zeros(len(ev))
    for i, e in enumerate(ev):
        age = 0 if e else age + 1; tp[i] = 1.0 if age < H else 0.0
    held = np.zeros(len(c)); ins = np.zeros(len(c), bool)
    for d, t_ in zip(dates, tp):
        j = pidx.get(d + timedelta(days=2))
        if j is not None: held[j] = t_; ins[j] = True
    for label, a, z in (("2012-2026", date(2012, 1, 1), date(2026, 12, 31)), ("2012-2020", date(2012, 1, 1), date(2020, 12, 31)), ("2021-2026", date(2021, 1, 1), date(2026, 12, 31))):
        m = ins & np.array([(d >= a) and (d <= z) for d in pd_])
        h_, r_ = held[m], ret[m]
        cost = COST * np.abs(np.diff(np.r_[0.0, h_, 0.0]))[1:]; cost[0] += COST * h_[0]
        pnl = NOTIONAL * (h_ * r_ - cost); bhp = NOTIONAL * r_
        print("  H=%2d %s: long %4.1f%% of days | rule Sharpe %5.2f, ann %6.1f%%, maxDD %6.0f | buy-and-hold Sharpe %5.2f, ann %6.1f%%, maxDD %6.0f" % (H, label, 100 * h_.mean(), sharpe(pnl), 100 * pnl.mean() * 365 / NOTIONAL, max_drawdown(pnl), sharpe(bhp), 100 * bhp.mean() * 365 / NOTIONAL, max_drawdown(bhp)))

print("=== D5. Buy-and-hold reference per sample (1,000 USD constant notional)")
for label, a, z in (("V 2021-05-08..2025-06-20", date(2021, 5, 8), date(2025, 6, 20)), ("L 2012-01-03..2025-06-20", date(2012, 1, 3), date(2025, 6, 20))):
    m = np.array([(d >= a) and (d <= z) for d in pd_]); bhp = NOTIONAL * ret[m]
    print("  %s: days %d, Sharpe %.2f, ann %.1f%%, maxDD %.0f" % (label, m.sum(), sharpe(bhp), 100 * bhp.mean() * 365 / NOTIONAL, max_drawdown(bhp)))
