"""Summarise the audit: when each column appears, revisions vs final, publication lag.
usage: python -I a2_audit_summary.py <audit_dir>"""
import sys
from pathlib import Path
import polars as pl
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(220)
d = Path(sys.argv[1])
hdr = pl.read_csv(d / "header_inventory.csv")
diff = pl.read_parquet(d / "vintage_vs_final.parquet").with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC"))
tails = pl.read_parquet(d / "vintage_tails.parquet")
final = pl.read_parquet(d / "final_wide.parquet")

# 1) first version in which each column exists
first_seen = diff.group_by("col").agg(first_commit=pl.col("commit_time").min(), last_commit=pl.col("commit_time").max(), versions=pl.len())
# 2) revisions: across all versions, how many versions carry at least one cell that differs from final
rev = diff.group_by("col").agg(versions_with_diff=(pl.col("n_diff") > 0).sum(), cells_compared=pl.col("n").sum(),
                               cells_diff=pl.col("n_diff").sum(), max_rel=pl.col("max_rel").max(),
                               last_version_with_diff=pl.col("commit_time").filter(pl.col("n_diff") > 0).max())
print(first_seen.join(rev, on="col").sort("col"))

# 3) first-published value per date vs final, and publication lag (hours after the day ends)
fp = tails.sort("commit_time").group_by(["col", "date"], maintain_order=True).first()
fl = final.unpivot(index="date", variable_name="col", value_name="final").drop_nulls("final")
j = fp.join(fl, on=["col", "date"], how="inner")
j = j.with_columns(rel=((pl.col("v") - pl.col("final")).abs() / pl.max_horizontal(pl.col("final").abs(), pl.lit(1e-12))),
                   lag_h=((pl.col("commit_time") - (pl.col("date").cast(pl.Datetime("us", "UTC")) + pl.duration(days=1))).dt.total_seconds() / 3600))
# keep only dates that were published in real time (first commit within 10 days of the date)
rt = j.filter(pl.col("lag_h") < 240)
print(rt.group_by("col").agg(rt_days=pl.len(), first=pl.col("date").min(), last=pl.col("date").max(),
                             revised=(pl.col("rel") > 1e-9).sum(), max_rel=pl.col("rel").max(),
                             lag_med=pl.col("lag_h").median(), lag_p99=pl.col("lag_h").quantile(0.99), lag_max=pl.col("lag_h").max()).sort("col"))
rt.write_parquet(d / "first_published.parquet")
# 4) gaps in the commit calendar
h = hdr.with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC")).sort("commit_time")
gaps = h.with_columns(gap_d=(pl.col("commit_time").diff().dt.total_seconds() / 86400)).filter(pl.col("gap_d") > 2.5)
print(gaps.select("commit_time", "gap_d", "n_cols", "last_date"))
print(h.group_by("n_cols").agg(first=pl.col("commit_time").min(), last=pl.col("commit_time").max(), n=pl.len()).sort("first"))
