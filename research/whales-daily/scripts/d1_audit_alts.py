"""Hindsight audit of the whale columns for one asset across every committed version. No return is used.
usage: python -I d1_audit_alts.py <repo_dir> <vintage_index.tsv> <asset> <out_dir>

Writes: header inventory, version-vs-final revision counts, the last 400 rows of every version (to rebuild the
signal exactly as it could be computed at the time), and the final file's columns."""
import io, subprocess, sys
from pathlib import Path
import polars as pl

COLS = ["SplyAdrBal1in100K", "SplyAdrBal1in10K", "SplyAdrBal1in1K", "SplyAdrTop100", "SplyCur", "PriceUSD",
        "SplyAdrBalNtv100", "SplyAdrBalNtv1K", "SplyAdrBalNtv10K", "SplyAdrBalNtv100K", "SplyAdrBalNtv1M", "SplyAdrTop1Pct"]
TAIL = 400


def read_blob(proc, oid):
    proc.stdin.write((oid + "\n").encode()); proc.stdin.flush()
    size = int(proc.stdout.readline().split()[2])
    data = proc.stdout.read(size); proc.stdout.read(1)
    return data


def parse(data):
    hdr = data[: data.index(b"\n")].decode().strip().split(",")
    datecol = "time" if "time" in hdr else ("date" if "date" in hdr else None)
    have = [c for c in COLS if c in hdr]
    if datecol is None or not have:
        return None, hdr
    df = pl.read_csv(io.BytesIO(data), columns=[datecol] + have, infer_schema_length=0).rename({datecol: "date"})
    df = df.with_columns(pl.col("date").str.slice(0, 10).str.to_date("%Y-%m-%d", strict=False)).drop_nulls("date")
    return df.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in have]), hdr


def main(repo, index_tsv, asset, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    idx = [l.split("\t") for l in Path(index_tsv).read_text().splitlines()]
    proc = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    final, _ = parse(read_blob(proc, idx[-1][2]))
    final_long = final.unpivot(index="date", variable_name="col", value_name="final")
    hdr_rows, diffs, tails = [], [], []
    for h, t, oid in idx:
        df, hdr = parse(read_blob(proc, oid))
        have = [] if df is None else [c for c in COLS if c in df.columns]
        hdr_rows.append({"commit_time": t, "n_cols": len(hdr), "n_rows": 0 if df is None else df.height, "have": ",".join(have)})
        if df is None:
            continue
        long = df.unpivot(index="date", variable_name="col", value_name="v").drop_nulls("v")
        j = long.join(final_long, on=["date", "col"], how="inner").drop_nulls("final")
        j = j.with_columns(rel=((pl.col("v") - pl.col("final")).abs() / pl.max_horizontal(pl.col("final").abs(), pl.lit(1e-12))))
        diffs.append(j.group_by("col").agg(n=pl.len(), n_diff=(pl.col("rel") > 1e-9).sum(), n_diff_1pct=(pl.col("rel") > 1e-2).sum(), med_rel_diff=pl.col("rel").filter(pl.col("rel") > 1e-9).median(),
                                           max_rel=pl.col("rel").max(), first_diff_date=pl.col("date").filter(pl.col("rel") > 1e-9).min()).with_columns(commit_time=pl.lit(t)))
        tails.append(df.sort("date").tail(TAIL).with_columns(commit_time=pl.lit(t)))
    proc.stdin.close()
    pl.DataFrame(hdr_rows).write_csv(out / f"{asset}_header_inventory.csv")
    pl.concat(diffs).write_parquet(out / f"{asset}_vintage_vs_final.parquet")
    pl.concat(tails, how="diagonal").with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC")).write_parquet(out / f"{asset}_vintage_tails.parquet")
    final.write_parquet(out / f"{asset}_final_wide.parquet")
    print(asset, "done", len(idx), "versions; final rows", final.height, final["date"].min(), final["date"].max())


if __name__ == "__main__":
    main(*sys.argv[1:5])
