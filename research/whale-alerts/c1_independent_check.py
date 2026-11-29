"""Independent recomputation of key numbers with pandas (shares no analysis code with p1_event_study.py).
usage: python c1_independent_check.py"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
S = json.load(open(os.path.join(OUT, "p1", "summary.json")))
ok_all = True


def cmp(label, mine, theirs, tol=2e-3):
    global ok_all
    ok = all((np.isnan(a) and np.isnan(b)) or abs(a - b) <= tol * max(1.0, abs(b)) for a, b in zip(mine, theirs))
    ok_all &= ok
    print(("OK   " if ok else "DIFF ") + label, "| recomputed", [round(float(a), 4) for a in mine], "| pipeline", [round(float(b), 4) for b in theirs])


a = pd.read_csv(os.path.join(OUT, "s1", "alerts.csv.gz"))
a = a[a["sym"] == "BTC"].drop_duplicates("id").copy()
a["ts"] = pd.to_datetime(a["utc"], utc=True)
a = a[a["ts"] >= "2023-01-01"].sort_values("id")
z = np.load(os.path.join(OUT, "s2", "btc_1m.npz"))
cents = np.concatenate([z["first"], z["first"][0] + np.cumsum(z["diff"].astype(np.int64))])
opens = pd.Series(cents / 100.0, index=pd.date_range(pd.Timestamp(int(z["start_ms"]), unit="ms", tz="UTC"), periods=len(cents), freq="1min"))
lo = np.log(opens)
entry = a["ts"].dt.floor("1min") + pd.Timedelta(minutes=1)
d = a[a["dir"] != 0]
e = entry.loc[d.index]
for H, row in zip((1, 5, 15, 60, 240, 1440), S["family_p"]):
    r = 1e4 * (lo.reindex(e + pd.Timedelta(minutes=H)).values - lo.reindex(e).values) * d["dir"].values
    day = d["ts"].dt.floor("1D").values
    s = pd.Series(r).groupby(day).sum(min_count=1).dropna()
    t = s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))
    sel = (d["ts"] < "2025-01-01").values
    cmp(f"family P, {H} min (n, mean, t by day, mean 2023-24, mean 2025-26)", [np.isfinite(r).sum(), np.nanmean(r), t, np.nanmean(r[sel]), np.nanmean(r[~sel])],
        [row["n"], row["mean_bps"], row["t_day"], row["mean_selection"], row["mean_evaluation"]])
# one tradeable cell: all directional, 15 minutes, evaluation period, net of 14 bps
r15 = 1e4 * (lo.reindex(e + pd.Timedelta(minutes=15)).values - lo.reindex(e).values) * d["dir"].values
ev = (d["ts"] >= "2025-01-01").values
cell = next(c for c in S["cells"] if c["cell"] == "all_directional" and c["H_min"] == 15)
cmp("cell all directional, 15 min, 2025-26 (n, gross, net)", [np.isfinite(r15[ev]).sum(), np.nanmean(r15[ev]), np.nanmean(r15[ev]) - 14.0], [cell["n_evaluation"], cell["gross_evaluation"], cell["net_evaluation"]])
# before the alert, 10 minutes
m0 = d["ts"].dt.floor("1min")
pre = 1e4 * (lo.reindex(m0).values - lo.reindex(m0 - pd.Timedelta(minutes=10)).values) * d["dir"].values
cmp("before the alert, 10 min (copy-signed mean)", [np.nanmean(pre)], [S["pre_alert_minutes"]["10"]["mean_bps"]])
# second clock: t+5 s to t+60 s
p = os.path.join(OUT, "s2", "btc_event_px_1s.csv.gz")
if os.path.exists(p) and S["second_clock"].get("windows"):
    x = pd.read_csv(p).dropna()
    j = d.merge(x, on="id")
    r = 1e4 * np.log(j["p_p60"] / j["p_p5"]) * j["dir"]
    w = next(w for w in S["second_clock"]["windows"] if w["from_s"] == 5 and w["to_s"] == 60)
    cmp("second clock, +5 s to +60 s (n, copy-signed mean)", [len(r), r.mean()], [w["directional_n"], w["directional_mean"]])
    r = 1e4 * np.log(j["p_p0"] / j["p_m600"]) * j["dir"]
    w = next(w for w in S["second_clock"]["windows"] if w["from_s"] == -600 and w["to_s"] == 0)
    cmp("second clock, -600 s to 0 (copy-signed mean)", [r.mean()], [w["directional_mean"]])
print("ALL OK" if ok_all else "SOME DIFFER")
