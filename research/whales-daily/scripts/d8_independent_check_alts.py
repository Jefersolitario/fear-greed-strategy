"""Independent recomputation for the altcoin extension with pandas/statsmodels (no code shared with the pipeline),
plus a rebuild of the ETH point-in-time signal for spot dates straight from the git objects.
usage: python -I d8_independent_check_alts.py <repo_dir> <vintage_index_eth.tsv> <raw_dir> <alts_dir> <results_dir>"""
import io, subprocess, sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
repo, vidx, raw, alts, res = sys.argv[1:6]
tests = pd.read_csv(f"{res}/alts_tests.csv"); pooled = pd.read_csv(f"{res}/alts_pooled.csv"); port = pd.read_csv(f"{res}/alts_portfolio_rules.csv")
BASE = {"p001": "SplyAdrBal1in100K", "p01": "SplyAdrBal1in10K", "p1": "SplyAdrBal1in1K", "top100": "SplyAdrTop100"}
allok = True


def cmp(label, mine, theirs, tol=2e-3):
    global allok
    ok = all(abs(a - b) <= tol * max(1.0, abs(b)) for a, b in zip(mine, theirs)); allok &= ok
    print(("OK   " if ok else "DIFF ") + label, "| recomputed", [round(float(a), 4) for a in mine], "| pipeline", [round(float(b), 4) for b in theirs])


def shares_from_csv(buf):
    df = pd.read_csv(buf, usecols=["time", "SplyCur"] + list(BASE.values()), low_memory=False)
    df["date"] = pd.to_datetime(df["time"].str[:10]); df = df.set_index("date").drop(columns="time").astype(float)
    df = df.dropna(subset=list(BASE.values()) + ["SplyCur"])
    df = df.reindex(pd.date_range(df.index.min(), df.index.max()))
    out = pd.DataFrame({c: df[col] / df["SplyCur"] for c, col in BASE.items()}); out["band"] = out["p01"] - out["p1"]
    return out


def rz(d, w=365):
    med = d.rolling(w).median().shift(1)
    mad = d.rolling(w).apply(lambda a: np.median(np.abs(a - np.median(a))), raw=True).shift(1)
    return ((d - med) / (1.4826 * mad)).clip(-4, 4)


def events(s):
    d1 = s.diff(); q = d1.abs().rolling(365).quantile(0.95).shift(1)
    return (np.sign(d1) * (d1.abs() > q)).fillna(0.0)


def price(a):
    p = pd.read_csv(f"{raw}/cm_{a}_2026-05-24.csv", usecols=["time", "PriceUSD"], low_memory=False)
    p["date"] = pd.to_datetime(p["time"].str[:10]); return p.dropna().set_index("date")["PriceUSD"].astype(float)


def hac(x, y, lags):
    df = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
    f = sm.OLS(df["y"], sm.add_constant(df["x"])).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return 100 * f.params["x"], f.tvalues["x"], len(df)


# ---------- 1) ETH: rebuild the point-in-time signal for spot dates from the git objects ----------
V_eth = pd.read_parquet(f"{alts}/eth_panel_V.parquet"); V_eth["date"] = pd.to_datetime(V_eth["date"]); V_eth = V_eth.set_index("date")
idx = pd.read_csv(vidx, sep="\t", names=["commit", "time", "oid"]); idx["time"] = pd.to_datetime(idx["time"], utc=True)
spots = ["2021-06-15", "2022-01-10", "2022-11-09", "2023-07-04", "2024-03-20", "2024-03-27", "2024-03-29", "2024-12-05", "2025-05-30"]
nbad = 0
for s in spots:
    D = pd.Timestamp(s); deadline = (D + pd.Timedelta(days=2)).tz_localize("UTC")
    cand = idx[(idx["time"] > (D + pd.Timedelta(days=1)).tz_localize("UTC")) & (idx["time"] <= deadline)]
    if cand.empty or D not in V_eth.index:
        print("   ", s, "no version by the deadline or not in panel:", cand.empty, D in V_eth.index); continue
    blob = subprocess.run(["git", "-C", repo, "cat-file", "-p", cand.iloc[-1]["oid"]], capture_output=True).stdout
    sh = shares_from_csv(io.BytesIO(blob))
    assert sh.index.max() == D, (s, sh.index.max())
    for c in ("p1", "top100", "band"):
        mine = [rz(sh[c].diff()).loc[D], rz(sh[c].diff(7)).loc[D], events(sh[c]).loc[D]]
        theirs = [V_eth.loc[D, f"rz_d1_{c}"], V_eth.loc[D, f"rz_d7_{c}"], V_eth.loc[D, f"ev_{c}"]]
        if not all(abs(a - b) < 1e-9 for a, b in zip(mine, theirs)):
            nbad += 1; print("DIFF", s, c, mine, theirs)
print(("OK   " if nbad == 0 else "DIFF ") + f"ETH point-in-time signal rebuilt from git objects on {len(spots)} dates x 3 cohorts x (rz_d1, rz_d7, event): mismatches {nbad}")
allok &= nbad == 0

# ---------- 2) never-revised coins from the last CSV; ETH events from the checked panel ----------
sig, ev, P = {}, {}, {}
for a in ("xrp", "doge", "ada"):
    sh = shares_from_csv(f"{raw}/cm_{a}_2025-06-19.csv")
    rt = pd.to_datetime(pd.read_parquet(f"{alts}/{a}_panel_V.parquet")["date"])
    sig[a] = {(c, tr): rz(sh[c].diff(1 if tr == "d1" else 7)).reindex(rt) for c in sh.columns for tr in ("d1", "d7")}
    e = {c: events(sh[c]) for c in sh.columns}
    for c in e:
        e[c][~e[c].index.isin(rt)] = 0.0
    ev[a] = e; P[a] = price(a)
P["eth"] = price("eth")
ev["eth"] = {c: V_eth[f"ev_{c}"].astype(float) for c in ("top100", "p01")}
sig["eth"] = {(c, tr): V_eth[f"rz_{tr}_{c}"] for c in ("p01",) for tr in ("d1",)}


def fwd(a, h):
    l = np.log(P[a]); return l.shift(-(1 + h)) - l.shift(-1)


b, t, n = hac(sig["ada"][("p001", "d1")], fwd("ada", 1).reindex(sig["ada"][("p001", "d1")].index), 6)
r = tests[(tests["sample"] == "V") & (tests.asset == "ada") & (tests.cohort == "p001") & (tests["transform"] == "d1") & (tests.h == 1)].iloc[0]
cmp("ADA p001 d1 h1, V (slope %, t, n)", [b, t, n], [r.slope_pct_per_sd, r.t_nw, r.n])
b, t, n = hac(sig["xrp"][("p1", "d1")], fwd("xrp", 30).reindex(sig["xrp"][("p1", "d1")].index), 35)
r = tests[(tests["sample"] == "V") & (tests.asset == "xrp") & (tests.cohort == "p1") & (tests["transform"] == "d1") & (tests.h == 30)].iloc[0]
cmp("XRP p1 d1 h30, V (slope %, t, n)", [b, t, n], [r.slope_pct_per_sd, r.t_nw, r.n])
ts = [hac(sig[a][("p01", "d1")], fwd(a, 1).reindex(sig[a][("p01", "d1")].index), 6)[1] for a in ("eth", "xrp", "doge", "ada")]
r = pooled[(pooled.kind == "usd") & (pooled.cohort == "p01") & (pooled["transform"] == "d1") & (pooled.h == 1)].iloc[0]
cmp("pooled p01 d1 h1 (mean t, t per asset)", [np.mean(ts)] + ts, [r.mean_t, r.t_eth, r.t_xrp, r.t_doge, r.t_ada])

# ---------- 3) the portfolio rule: 100 richest, hold 30 days ----------
cal = pd.date_range("2021-05-06", "2025-06-18")
for mode in ("long_flat", "long_short"):
    tot = 0.0
    for a in ("eth", "xrp", "doge", "ada"):
        e = ev[a]["top100"].reindex(cal).fillna(0.0).values
        tp = np.zeros(len(e)); last, age = 0.0, 10 ** 9
        for i, x in enumerate(e):
            if x != 0: last, age = x, 0
            else: age += 1
            tp[i] = last if age < 30 else 0.0
        if mode == "long_flat": tp = np.maximum(tp, 0.0)
        held = pd.Series(tp, index=cal + pd.Timedelta(days=2))
        ret = P[a].pct_change().reindex(held.index)
        cost = 0.001 * (held.shift(-1).fillna(0.0) - held).abs(); cost.iloc[0] += 0.001 * abs(held.iloc[0])
        tot = tot + 1000 * (held * ret - cost)
    cum = tot.cumsum(); dd = (cum - cum.cummax().clip(lower=0)).min()
    r = port[(port.cohort == "top100") & (port.H == 30) & (port["mode"] == mode)].iloc[0]
    cmp(f"portfolio top100 H30 {mode} (Sharpe, ann %, maxDD)", [tot.mean() / tot.std(ddof=1) * np.sqrt(365), 100 * tot.mean() * 365 / 4000, dd], [r.sharpe, r.ann_return_pct, r.max_dd_usd])
print("ALL OK" if allok else "SOME DIFFER")
