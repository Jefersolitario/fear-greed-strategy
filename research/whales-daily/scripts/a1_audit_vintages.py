"""Hindsight audit of the whale columns of csv/btc.csv across every committed version.

usage: python -I a1_audit_vintages.py <repo_dir> <vintage_index.tsv> <out_dir>

For every version: which whale columns exist, how many cells differ from the LAST version
(dates present in both, both non-null), and the values of the last 45 rows (to rebuild
first-published values and the publication lag).
"""
import io, subprocess, sys
from pathlib import Path
import polars as pl

COLS = ["SplyAdrBalNtv100", "SplyAdrBalNtv1K", "SplyAdrBalNtv10K", "SplyAdrBalNtv100K",
        "AdrBalNtv100Cnt", "AdrBalNtv1KCnt", "AdrBalNtv10KCnt", "SplyAdrTop100", "SplyAdrTop1Pct",
        "SplyCur", "PriceUSD", "TxTfrValAdjNtv", "TxTfrValMeanNtv", "FlowInExNtv", "FlowOutExNtv",
        "SplyAct1d", "SplyAct7d", "SplyAct30d", "SplyAct1yr"]
TAIL = 45


def read_blob(proc, oid):
    proc.stdin.write((oid + "\n").encode()); proc.stdin.flush()
    head = proc.stdout.readline().split()
    size = int(head[2])
    data = proc.stdout.read(size)
    proc.stdout.read(1)
    return data


def parse(data):
    hdr = data[: data.index(b"\n")].decode().strip().split(",")
    datecol = "time" if "time" in hdr else ("date" if "date" in hdr else None)
    if datecol is None:
        return None, hdr
    have = [c for c in COLS if c in hdr]
    df = pl.read_csv(io.BytesIO(data), columns=[datecol] + have, infer_schema_length=0)
    df = df.rename({datecol: "date"}).with_columns(pl.col("date").str.slice(0, 10).str.to_date("%Y-%m-%d", strict=False))
    df = df.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in have]).drop_nulls("date")
    return df, hdr


def main(repo, index_tsv, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    idx = [l.split("\t") for l in Path(index_tsv).read_text().splitlines()]
    proc = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    final, _ = parse(read_blob(proc, idx[-1][2]))
    final_long = final.unpivot(index="date", variable_name="col", value_name="final")
    rows_hdr, rows_diff, tails = [], [], []
    for i, (h, t, oid) in enumerate(idx):
        df, hdr = parse(read_blob(proc, oid))
        if df is None:
            rows_hdr.append({"commit": h, "commit_time": t, "n_cols": len(hdr), "n_rows": 0, "have": ""}); continue
        have = [c for c in COLS if c in df.columns]
        rows_hdr.append({"commit": h, "commit_time": t, "n_cols": len(hdr), "n_rows": df.height,
                         "last_date": str(df["date"].max()), "have": ",".join(have)})
        if not have:
            continue
        long = df.unpivot(index="date", variable_name="col", value_name="v").drop_nulls("v")
        j = long.join(final_long, on=["date", "col"], how="inner").drop_nulls("final")
        j = j.with_columns(rel=((pl.col("v") - pl.col("final")).abs() / pl.max_horizontal(pl.col("final").abs(), pl.lit(1e-12))))
        agg = j.group_by("col").agg(n=pl.len(), n_diff=(pl.col("rel") > 1e-9).sum(), max_rel=pl.col("rel").max(),
                                    first_diff_date=pl.col("date").filter(pl.col("rel") > 1e-9).min(),
                                    last_diff_date=pl.col("date").filter(pl.col("rel") > 1e-9).max())
        rows_diff.append(agg.with_columns(commit_time=pl.lit(t)))
        tl = long.filter(pl.col("date") > df["date"].max() - pl.duration(days=TAIL))
        tails.append(tl.with_columns(commit_time=pl.lit(t)))
        if i % 200 == 0:
            print(i, t, len(hdr), df.height, file=sys.stderr)
    proc.stdin.close()
    pl.DataFrame(rows_hdr).write_csv(out / "header_inventory.csv")
    pl.concat(rows_diff).write_parquet(out / "vintage_vs_final.parquet")
    tails = pl.concat(tails).with_columns(pl.col("commit_time").str.to_datetime(time_zone="UTC"))
    tails.write_parquet(out / "vintage_tails.parquet")
    final.write_parquet(out / "final_wide.parquet")
    print("done", len(idx), "versions")


if __name__ == "__main__":
    main(*sys.argv[1:4])
