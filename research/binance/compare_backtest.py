"""Re-run every rule's backtest on Binance BTCUSDT closes and compare it with the published one.

    python research/binance/compare_backtest.py

Reads data/ (the stored inputs) and research/binance/btcusdt_daily.csv (written by fetch_binance_closes.py).
Writes research/binance/backtest_comparison.csv and research/binance/close_differences.csv. Publishes nothing:
the results/ folder is not touched.

The Binance run replaces every stored close from 17 Aug 2017 (Binance's first day) on. Closes before that day are
kept, only so that the 200- and 730-day price averages have their history; no backtest fill happens before
1 Feb 2018. Each rule keeps its own window: its backtest_start to the day before its paper_start.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import polars as pl

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fng import cli, data  # noqa: E402
from fng.engine import run_rule  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
COLS = ["buys", "pnl", "return_pct", "sharpe", "sortino", "max_dd"]


def trade_days(inputs: pl.DataFrame, cfg: dict, cmc: pl.DataFrame) -> dict[str, tuple[list, list]]:
    """Buy days and sale days of each rule's backtest, the way cli.build runs it."""
    dates = inputs["date"].to_list()
    close = inputs["close"].to_numpy().astype(float)
    day_before = cmc.select((pl.col("date") + pl.duration(days=1)).alias("date"), "cmc")
    index = {"alt": inputs["fng"].cast(pl.Float64).to_numpy(),
             "cmc": inputs.select("date").join(day_before, on="date", how="left").sort("date")["cmc"].cast(pl.Float64).to_numpy()}
    d = np.array([x.toordinal() for x in dates])
    out = {}
    for r in cfg["rules"]:
        active = (d >= r["backtest_start"].toordinal()) & (d < r["paper_start"].toordinal())
        sim = run_rule(index[r["rule"].index], close, r["rule"], active=active)
        buys = [dates[i] for i in np.where(sim["bought"])[0]]
        sells = [dates[i] for i in np.where((sim["trades"] > 0) & ~sim["bought"])[0]]
        out[r["id"]] = (buys, sells)
    return out


def main() -> int:
    cfg = cli.load_config(ROOT / "strategies.toml")
    cmc = data.load_cmc(ROOT / "data")
    stored = data.load_inputs(ROOT / "data")
    binance = pl.read_csv(HERE / "btcusdt_daily.csv", try_parse_dates=True).rename({"close": "binance"})

    # the stored run must reproduce what is published, or the comparison means nothing
    published = pl.read_parquet(ROOT / "results" / "backtest_summary.parquet")
    _, old = cli.build(stored, cfg, cmc)
    chk = published.select("strategy_id", *COLS).join(old.select("strategy_id", *COLS), on="strategy_id", suffix="_now")
    for c in ("buys", "pnl", "max_dd"):
        if (chk[c] - chk[f"{c}_now"]).abs().max() > 0.01:
            raise SystemExit(f"stored inputs no longer reproduce the published backtest ({c})")

    on_binance = stored.join(binance, on="date", how="left").with_columns(
        pl.coalesce("binance", "close").alias("close"),
        pl.when(pl.col("binance").is_not_null()).then(pl.lit("binance_btcusdt")).otherwise("close_source").alias("close_source"),
    ).drop("binance")
    for r in cfg["rules"]:
        missing = on_binance.filter((pl.col("date") >= r["backtest_start"]) & (pl.col("date") < r["paper_start"]) & (pl.col("close_source") != "binance_btcusdt"))
        if missing.height:
            raise SystemExit(f"{r['id']}: {missing.height} days of its window have no Binance close, first {missing['date'][0]}")
    _, new = cli.build(on_binance, cfg, cmc)

    days_old, days_new = trade_days(stored, cfg, cmc), trade_days(on_binance, cfg, cmc)
    rows = []
    for r in cfg["rules"]:
        sid = r["id"]
        o = old.filter(pl.col("strategy_id") == sid).row(0, named=True)
        n = new.filter(pl.col("strategy_id") == sid).row(0, named=True)
        row = {"strategy_id": sid, "name": r["name"], "window_start": str(r["backtest_start"]), "window_end": str(r["paper_start"] - __import__("datetime").timedelta(days=1))}
        for c in COLS:
            row[f"{c}_published"], row[f"{c}_binance"] = o[c], n[c]
        row["pnl_change"] = n["pnl"] - o["pnl"]
        row["sells"] = len(days_old[sid][1])
        row["buy_days_changed"] = len(set(days_old[sid][0]) ^ set(days_new[sid][0]))
        row["sell_days_changed"] = len(set(days_old[sid][1]) ^ set(days_new[sid][1]))
        rows.append(row)
    table = pl.DataFrame(rows)
    table.write_csv(HERE / "backtest_comparison.csv", float_precision=4)

    diff = stored.join(binance, on="date", how="inner").with_columns(bps=(pl.col("binance") / pl.col("close") - 1) * 1e4)
    diff.select("date", "close_source", pl.col("close").alias("stored_close"), pl.col("binance").alias("binance_close"), "bps") \
        .write_csv(HERE / "close_differences.csv", float_precision=2)

    def summary(df: pl.DataFrame, label: str) -> dict:
        a = df["bps"].abs()
        return {"sample": label, "days": df.height, "first": df["date"].min(), "last": df["date"].max(),
                "median_abs_bps": a.median(), "p99_abs_bps": a.quantile(0.99, "linear"), "median_bps": df["bps"].median()}

    parts = [summary(diff, "all overlapping days"), summary(diff.filter(pl.col("date") >= pl.date(2018, 2, 1)), "from 2018-02-01")]
    parts += [summary(diff.filter(pl.col("close_source") == s), f"stored as {s}") for s in diff["close_source"].unique(maintain_order=True)]
    with pl.Config(tbl_rows=40, tbl_cols=30, tbl_width_chars=250, float_precision=2):
        print(pl.DataFrame(parts))
        print("largest differences:")
        print(diff.sort(pl.col("bps").abs(), descending=True).head(5).select("date", "close_source", "close", "binance", "bps"))
        print(table.select("strategy_id", "buys_published", "buys_binance", "pnl_published", "pnl_binance", "pnl_change",
                           "return_pct_published", "return_pct_binance", "sharpe_published", "sharpe_binance",
                           "sortino_published", "sortino_binance", "max_dd_published", "max_dd_binance", "buy_days_changed", "sell_days_changed"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
