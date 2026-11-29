"""Build the price series and the signal panels. No return is used here.
usage: python -I b1_build_panels.py <final_wide.parquet> <first_published.parquet> <cm_upstream_btc.csv>
                                     <fg_inputs_snapshot.csv> <fg_live_daily.csv> <obm_spent_ge365.csv> <obm_supply.csv> <out_dir>"""
import sys
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import *
from stats import rolling_prior

final_p, fp_p, cm_up, fg_snap, fg_live, obm_spent, obm_supply, out = sys.argv[1:9]
out = Path(out); out.mkdir(parents=True, exist_ok=True)

# ---------- price ----------
cm = (pl.read_csv(cm_up, columns=["time", "PriceUSD"], infer_schema_length=0)
      .with_columns(date=pl.col("time").str.slice(0, 10).str.to_date(), close=pl.col("PriceUSD").cast(pl.Float64, strict=False))
      .drop_nulls("close").select("date", "close").with_columns(source=pl.lit("coinmetrics")))
fg = pl.concat([pl.read_csv(f, columns=["date", "close", "close_source"], schema_overrides={"date": pl.Date, "close": pl.Float64}) for f in (fg_snap, fg_live)]).rename({"close_source": "source"}).drop_nulls("close")
ov = cm.join(fg, on="date", suffix="_fg").filter(pl.col("date") >= pl.date(2025, 1, 1)).with_columns(rel=(pl.col("close_fg") / pl.col("close") - 1).abs())
print("price overlap 2025+ CM vs fear-greed repo: n=%d  median |diff| %.5f  p99 %.5f  max %.5f" % (ov.height, ov["rel"].median(), ov["rel"].quantile(0.99), ov["rel"].max()))
price = pl.concat([cm, fg.filter(pl.col("date") > cm["date"].max())]).sort("date")
cal = pl.DataFrame({"date": pl.date_range(price["date"].min(), price["date"].max(), "1d", eager=True)})
price = cal.join(price, on="date", how="left")
print("price: %s .. %s, missing days %d; sources after CM: %s" % (price["date"].min(), price["date"].max(), price["close"].null_count(),
      price.filter(pl.col("source") != "coinmetrics").group_by("source").len().to_dicts()))
price.write_parquet(out / "price.parquet")


def robust_z(d):
    med = rolling_prior(d, WINDOW, lambda sw: np.median(sw, axis=1))
    mad = rolling_prior(d, WINDOW, lambda sw: np.median(np.abs(sw - np.median(sw, axis=1, keepdims=True)), axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (d - med) / (1.4826 * mad)
    z[~np.isfinite(z)] = np.nan
    return np.clip(z, -CLIP, CLIP)


# ---------- family A ----------
f = pl.read_parquet(final_p).sort("date")
cal = pl.DataFrame({"date": pl.date_range(f["date"].min(), f["date"].max(), "1d", eager=True)})
f = cal.join(f, on="date", how="left")
assert f.height == (f["date"].max() - f["date"].min()).days + 1
A = f.select("date", "SplyCur", *COHORT_COLS.values())
A = A.with_columns([(pl.col(col) / pl.col("SplyCur")).alias(f"share_{c}") for c, col in COHORT_COLS.items()])
A = A.with_columns(share_band1k_10k=pl.col("share_ge1k") - pl.col("share_ge10k"))
cols = {"date": A["date"]}
for c in COHORTS:
    s = A[f"share_{c}"].to_numpy()
    d1 = np.full(len(s), np.nan); d1[1:] = s[1:] - s[:-1]
    d7 = np.full(len(s), np.nan); d7[7:] = s[7:] - s[:-7]
    q = rolling_prior(np.abs(d1), WINDOW, lambda sw: np.quantile(sw, EVENT_Q, axis=1))
    ev = np.where(np.isnan(q) | np.isnan(d1), 0, np.where(np.abs(d1) > q, np.sign(d1), 0)).astype(np.int8)
    cols |= {f"share_{c}": s, f"d1_{c}": d1, f"d7_{c}": d7, f"rz_d1_{c}": robust_z(d1), f"rz_d7_{c}": robust_z(d7), f"ev_{c}": ev}
A = pl.DataFrame(cols)
# real-time availability: the state of day D was in a committed file by 00:00 UTC of D+2 (the close of D+1)
fp = pl.read_parquet(fp_p).filter(pl.col("col") == "SplyAdrBalNtv1K").select("date", "commit_time", "lag_h")
A = A.join(fp, on="date", how="left").with_columns(rt_ok=(pl.col("lag_h") <= 24.0).fill_null(False))
A.write_parquet(out / "panel_A.parquet")
v = A.filter((pl.col("date") >= V_FIRST_SIGNAL_DAY) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
print("family A: %s .. %s; V days %d, published by the close of D+1: %d (%.1f%%)" % (A["date"].min(), A["date"].max(), v.height, v["rt_ok"].sum(), 100 * v["rt_ok"].mean()))
for c in COHORTS:
    l = A.filter((pl.col("date") >= L_FIRST_SIGNAL_DAY) & (pl.col("date") <= A_LAST_SIGNAL_DAY))
    print("  %-11s L: events %4d (up %d, down %d), rz_d1 missing %d | V: events %d (up %d, down %d)" % (
        c, (l[f"ev_{c}"] != 0).sum(), (l[f"ev_{c}"] > 0).sum(), (l[f"ev_{c}"] < 0).sum(), l[f"rz_d1_{c}"].is_nan().sum() + l[f"rz_d1_{c}"].null_count(),
        ((v[f"ev_{c}"] != 0) & v["rt_ok"]).sum(), ((v[f"ev_{c}"] > 0) & v["rt_ok"]).sum(), ((v[f"ev_{c}"] < 0) & v["rt_ok"]).sum()))

# ---------- family B ----------
sp = pl.read_csv(obm_spent, columns=["date", "value"], schema_overrides={"date": pl.Date, "value": pl.Float64}).rename({"value": "spent365"})
su = pl.read_csv(obm_supply, columns=["date", "value"], schema_overrides={"date": pl.Date, "value": pl.Float64}).rename({"value": "supply"})
B = sp.join(su, on="date", how="inner").sort("date")
assert B.height == (B["date"].max() - B["date"].min()).days + 1
x = (B["spent365"] / B["supply"]).to_numpy().copy()
x[~np.isfinite(x)] = np.nan
q = rolling_prior(x, WINDOW, lambda sw: np.quantile(sw, EVENT_Q, axis=1))
ev = np.where(np.isnan(q) | np.isnan(x), 0, (x > q).astype(int)).astype(np.int8)
B = B.with_columns(x=pl.Series(x), rz=pl.Series(robust_z(np.log(1e-9 + x))), ev=pl.Series(ev))
B.write_parquet(out / "panel_B.parquet")
b = B.filter(pl.col("date") >= L_FIRST_SIGNAL_DAY)
print("family B: %s .. %s; events since 2012: %d of %d days" % (B["date"].min(), B["date"].max(), b["ev"].sum(), b.height))
