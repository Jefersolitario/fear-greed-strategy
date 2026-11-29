"""Audit of two Open Bitcoin Metrics files across every committed version: revisions and publication lag.
usage: python -I a3_obm_audit.py <repo_dir> <out_dir> <path1> [<path2> ...]"""
import io, subprocess, sys
from pathlib import Path
import polars as pl
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_width_chars(200)
repo, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
for path in sys.argv[3:]:
    log = subprocess.run(["git", "-C", repo, "log", "--reverse", "--format=%H %cI", "--", path], capture_output=True, text=True).stdout.split("\n")
    vers = []
    for line in log:
        if not line.strip():
            continue
        h, t = line.split()
        data = subprocess.run(["git", "-C", repo, "show", f"{h}:{path}"], capture_output=True).stdout
        df = pl.read_csv(io.BytesIO(data), columns=["date", "value"], schema_overrides={"date": pl.Date, "value": pl.Float64})
        vers.append((h, t, df))
    final = vers[-1][2].rename({"value": "final"})
    rows, firsts = [], []
    for h, t, df in vers:
        j = df.join(final, on="date", how="inner")
        rel = ((j["value"] - j["final"]).abs() / j["final"].abs().clip(1e-12, None))
        rows.append({"commit_time": t, "last_date": df["date"].max(), "n": df.height, "n_diff": int((rel > 1e-9).sum()), "max_rel": float(rel.max())})
        firsts.append(df.tail(30).with_columns(commit_time=pl.lit(t)))
    r = pl.DataFrame(rows).with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC"))
    r = r.with_columns(lag_d=((pl.col("commit_time") - (pl.col("last_date").cast(pl.Datetime("us", "UTC")) + pl.duration(days=1))).dt.total_seconds() / 86400))
    name = Path(path).stem
    r.write_csv(out / f"obm_audit_{name}.csv")
    print("==", name, "versions", r.height, "| first commit", r["commit_time"].min(), "| last", r["commit_time"].max())
    print("versions with any cell different from the last version:", int((r["n_diff"] > 0).sum()), "| max rel diff", r["max_rel"].max())
    print("lag of newest row behind commit time, days: median %.2f  p90 %.2f  max %.2f  min %.2f" % (r["lag_d"].median(), r["lag_d"].quantile(0.9), r["lag_d"].max(), r["lag_d"].min()))
    gaps = r.with_columns(gap=(pl.col("commit_time").diff().dt.total_seconds() / 86400)).filter(pl.col("gap") > 1.5)
    print("commit gaps > 1.5 days:", gaps.height, gaps.select("commit_time", "gap").head(8))
    print(r.filter(pl.col("n_diff") > 0).head(5))
