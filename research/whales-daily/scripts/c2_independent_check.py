"""Independent recomputation of key numbers from the raw CSV files with pandas and statsmodels (no shared code).
usage: python -I c2_independent_check.py <cm_fork_btc.csv> <cm_upstream_btc.csv> <fg_inputs_snapshot.csv> <fg_live_daily.csv> <obm_spent365.csv> <obm_supply.csv> <first_published.parquet> <results_dir>"""
import sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
fork, up, fg1, fg2, obm_s, obm_y, fp, res = sys.argv[1:9]
tests = pd.read_csv(f"{res}/tests.csv"); rules = pd.read_csv(f"{res}/rules.csv")

px = pd.read_csv(up, usecols=["time", "PriceUSD"], low_memory=False); px["date"] = pd.to_datetime(px["time"].str[:10]); px = px.dropna(subset=["PriceUSD"]).set_index("date")["PriceUSD"].astype(float)
fgp = pd.concat([pd.read_csv(f, usecols=["date", "close"]) for f in (fg1, fg2)]); fgp["date"] = pd.to_datetime(fgp["date"]); fgp = fgp.dropna().set_index("date")["close"]
P = pd.concat([px, fgp[fgp.index > px.index.max()]]).sort_index(); P = P[~P.index.duplicated()]
lnp = np.log(P)

def rz(d, w=365):
    med = d.rolling(w).median().shift(1)
    mad = d.rolling(w).apply(lambda a: np.median(np.abs(a - np.median(a))), raw=True).shift(1)
    return ((d - med) / (1.4826 * mad)).clip(-4, 4)

def hac(x, y, lags):
    df = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
    f = sm.OLS(df["y"], sm.add_constant(df["x"])).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return 100 * f.params["x"], f.tvalues["x"], len(df)

cm = pd.read_csv(fork, usecols=["time", "SplyCur", "SplyAdrBalNtv1K", "SplyAdrBalNtv10K"], low_memory=False); cm["date"] = pd.to_datetime(cm["time"].str[:10]); cm = cm.set_index("date").drop(columns="time").astype(float)
cm = cm.reindex(pd.date_range(cm.index.min(), cm.index.max()))
sh1k, sh10k = cm["SplyAdrBalNtv1K"] / cm["SplyCur"], cm["SplyAdrBalNtv10K"] / cm["SplyCur"]
band = sh1k - sh10k
fpd = pd.read_parquet(fp); fpd = fpd[fpd["col"] == "SplyAdrBalNtv1K"]; rt_days = set(pd.to_datetime(fpd.loc[fpd["lag_h"] <= 24, "date"]))

def fwd(h, off=1):
    return (lnp.shift(-(off + h)) - lnp.shift(-off))

def cmp(label, mine, theirs, tol=2e-3):
    ok = all(abs(a - b) <= tol * max(1.0, abs(b)) for a, b in zip(mine, theirs))
    print(("OK   " if ok else "DIFF ") + label, "| recomputed", [round(float(a), 4) for a in mine], "| pipeline", [round(float(b), 4) for b in theirs])
    return ok

allok = True
# 1) A:V ge10k d1 h=30
x = rz(sh10k.diff()); xV = x[(x.index >= "2021-05-06") & (x.index <= "2025-06-18")]; xV = xV[xV.index.isin(rt_days)]
b, t, n = hac(xV, fwd(30).reindex(xV.index), 35)
r = tests[(tests.test == "A:V:ge10k:d1") & (tests.h == 30)].iloc[0]
allok &= cmp("A:V ge10k d1 h30 (slope %, t, n)", [b, t, n], [r.slope_pct_per_sd, r.t_nw, r.n])
# 2) A:L ge1k d7 h=7
x = rz(sh1k.diff(7)); xL = x[(x.index >= "2012-01-01") & (x.index <= "2025-06-18")]
b, t, n = hac(xL, fwd(7).reindex(xL.index), 12)
r = tests[(tests.test == "A:L:ge1k:d7") & (tests.h == 7)].iloc[0]
allok &= cmp("A:L ge1k d7 h7 (slope %, t, n)", [b, t, n], [r.slope_pct_per_sd, r.t_nw, r.n])
# 3) B h=7
s = pd.read_csv(obm_s, usecols=["date", "value"]); y_ = pd.read_csv(obm_y, usecols=["date", "value"])
s["date"] = pd.to_datetime(s["date"]); y_["date"] = pd.to_datetime(y_["date"])
xb = (s.set_index("date")["value"] / y_.set_index("date")["value"]).replace([np.inf, -np.inf], np.nan)
zb = rz(np.log(1e-9 + xb)); zb = zb[zb.index >= "2012-01-01"]
b, t, n = hac(zb, fwd(7).reindex(zb.index), 12)
r = tests[(tests.test == "B:L:spent365") & (tests.h == 7)].iloc[0]
allok &= cmp("B spent365 h7 (slope %, t, n)", [b, t, n], [r.slope_pct_per_sd, r.t_nw, r.n])
# 4) rule A:V band1k_10k H7 long/short
d1 = band.diff(); q = d1.abs().rolling(365).quantile(0.95).shift(1)
ev = (np.sign(d1) * (d1.abs() > q)).fillna(0.0)
ev[~ev.index.isin(rt_days)] = 0.0
tp = pd.Series(0.0, index=ev.index); last, age = 0.0, 10 ** 9
for i, e in enumerate(ev.values):
    if e != 0: last, age = e, 0
    else: age += 1
    tp.iloc[i] = last if age < 7 else 0.0
tp = tp[(tp.index >= "2021-05-06") & (tp.index <= "2025-06-18")]
held = tp.copy(); held.index = held.index + pd.Timedelta(days=2)
ret = P.pct_change().reindex(held.index)
turn = held.diff().abs(); turn.iloc[0] = abs(held.iloc[0])
closing = held.shift(-1).fillna(0.0) - held                      # trade at the close of day t for day t+1
cost = 0.001 * closing.abs(); cost.iloc[0] += 0.001 * abs(held.iloc[0])
pnl = 1000 * (held * ret - cost)
sh = pnl.mean() / pnl.std(ddof=1) * np.sqrt(365)
cum = pnl.cumsum(); dd = (cum - cum.cummax().clip(lower=0)).min()
r = rules[rules.rule == "A:V:band1k_10k:H7:long_short"].iloc[0]
allok &= cmp("rule A:V band1k_10k H7 L/S (Sharpe, pnl, maxDD, days)", [sh, pnl.sum(), dd, len(pnl)], [r.sharpe, r.pnl_usd, r.max_dd_usd, r.days])
bh = 1000 * ret
allok &= cmp("buy-and-hold V (Sharpe, ann %)", [bh.mean() / bh.std(ddof=1) * np.sqrt(365), 100 * bh.mean() * 365 / 1000], [r.bh_sharpe, r.bh_ann_return_pct])
# 5) rule B flat for 7 days after an event
qb = xb.rolling(365).quantile(0.95).shift(1); evb = (xb > qb).astype(float)
out = pd.Series(0.0, index=evb.index); age = 10 ** 9
for i, e in enumerate(evb.values):
    age = 0 if e else age + 1
    out.iloc[i] = 1.0 if age < 7 else 0.0
tpb = (1.0 - out)[out.index >= "2012-01-01"]
held = tpb.copy(); held.index = held.index + pd.Timedelta(days=2); held = held[held.index <= P.index.max()]
ret = P.pct_change().reindex(held.index)
cost = 0.001 * (held.shift(-1).fillna(0.0) - held).abs(); cost.iloc[0] += 0.001 * abs(held.iloc[0])
pnl = 1000 * (held * ret - cost)
r = rules[rules.rule == "B:L:spent365:H7:long_except_flat"].iloc[0]
allok &= cmp("rule B flat 7 days after event (Sharpe, ann %, days)", [pnl.mean() / pnl.std(ddof=1) * np.sqrt(365), 100 * pnl.mean() * 365 / 1000, len(pnl)], [r.sharpe, r.ann_return_pct, r.days])
print("ALL OK" if allok else "SOME DIFFER")
