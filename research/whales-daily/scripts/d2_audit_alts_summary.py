"""Summarise the altcoin audit. No return is used. usage: python -I d2_audit_alts_summary.py <audit_dir>"""
import sys
from datetime import date
from pathlib import Path
import polars as pl
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(230); pl.Config.set_float_precision(4)
d = Path(sys.argv[1])
KEY = ["SplyAdrBal1in100K", "SplyAdrBal1in10K", "SplyAdrBal1in1K", "SplyAdrTop100", "SplyCur", "PriceUSD"]
for a in ("eth", "xrp", "bnb", "doge", "ada"):
    diff = pl.read_parquet(d / f"{a}_vintage_vs_final.parquet").with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC")).filter(pl.col("col").is_in(KEY))
    tails = pl.read_parquet(d / f"{a}_vintage_tails.parquet")
    final = pl.read_parquet(d / f"{a}_final_wide.parquet").sort("date")
    print(f"\n================ {a.upper()} ================")
    s = diff.group_by("col").agg(first_version=pl.col("commit_time").min().dt.date(), versions=pl.len(), versions_with_diff=(pl.col("n_diff") > 0).sum(),
                                 last_version_with_diff=pl.col("commit_time").filter(pl.col("n_diff") > 0).max().dt.date(),
                                 max_cells_diff_in_a_version=pl.col("n_diff").max(), max_cells_diff_gt1pct=pl.col("n_diff_1pct").max(),
                                 typical_med_rel_diff=pl.col("med_rel_diff").median(), max_rel=pl.col("max_rel").max()).sort("col")
    print(s)
    # first-published value of each day against the final value, for days published in real time
    rows = []
    for c in KEY:
        if c not in tails.columns:
            continue
        t = tails.select("date", "commit_time", pl.col(c).alias("v")).drop_nulls("v").sort("commit_time")
        fp = t.group_by("date", maintain_order=True).first()
        j = fp.join(final.select("date", pl.col(c).alias("final")), on="date").drop_nulls("final")
        j = j.with_columns(rel=((pl.col("v") - pl.col("final")).abs() / pl.max_horizontal(pl.col("final").abs(), pl.lit(1e-12))),
                           lag_h=((pl.col("commit_time") - (pl.col("date").cast(pl.Datetime("us", "UTC")) + pl.duration(days=1))).dt.total_seconds() / 3600))
        rt = j.filter((pl.col("lag_h") < 240) & (pl.col("date") >= date(2021, 5, 6)))
        if rt.height == 0:
            continue
        rows.append({"col": c, "rt_days": rt.height, "first": rt["date"].min(), "last": rt["date"].max(), "revised_pct": 100 * (rt["rel"] > 1e-9).mean(), "revised_gt1pct_pct": 100 * (rt["rel"] > 1e-2).mean(),
                     "median_rel_when_revised": rt.filter(pl.col("rel") > 1e-9)["rel"].median(), "lag_med_h": rt["lag_h"].median(), "lag_p99_h": rt["lag_h"].quantile(0.99),
                     "by_close_D+1_pct": 100 * (rt["lag_h"] <= 24).mean()})
    print(pl.DataFrame(rows))
    # quality of the final series in the V window: nulls, frozen stretches, size of daily changes of the share
    v = final.filter((pl.col("date") >= date(2020, 5, 1)) & (pl.col("date") <= date(2025, 6, 18)))
    q = []
    for c in KEY[:4]:
        sh = (v[c] / v["SplyCur"])
        d1 = sh.diff()
        if sh.drop_nulls().len() < 10:
            q.append({"col": c, "days": v.height, "nulls": v[c].null_count()}); continue
        q.append({"col": c, "days": v.height, "nulls": v[c].null_count(), "zero_change_days": int((d1 == 0).sum()), "share_now": sh.drop_nulls()[-1],
                  "share_min": sh.min(), "share_max": sh.max(), "median_abs_d1_bp_of_supply": 1e4 * d1.abs().median(), "p95_abs_d1_bp": 1e4 * d1.abs().quantile(0.95), "max_abs_d1_bp": 1e4 * d1.abs().max()})
    print(pl.DataFrame(q))
    yr = final.with_columns(y=pl.col("date").dt.year()).group_by("y").agg(rows=pl.len(), cohort_nonnull=pl.col("SplyAdrBal1in10K").is_not_null().sum(), splycur_nonnull=pl.col("SplyCur").is_not_null().sum(), price_nonnull=pl.col("PriceUSD").is_not_null().sum()).sort("y")
    print(yr.filter(pl.col("y") >= 2019))
    print("final file: first date with cohort data", final.drop_nulls("SplyAdrBal1in10K")["date"].min(), "| last", final.drop_nulls("SplyAdrBal1in10K")["date"].max(),
          "| first price", final.drop_nulls("PriceUSD")["date"].min(), "| SplyCur nulls after first cohort date:", final.filter(pl.col("date") >= final.drop_nulls("SplyAdrBal1in10K")["date"].min())["SplyCur"].null_count())
