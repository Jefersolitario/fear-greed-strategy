"""The results contract every strategy publishes, so one dashboard can read them all.

Layout under a results root (a folder, gs://bucket/prefix, s3://..., anything fsspec can open):

    index.json                      {"contract_version": 1, "source": ..., "strategies": [ids], "updated_utc": ...}
    backtest_summary.parquet        one row per tested variant
    <strategy_id>/manifest.json     id, name, market, currency, days_per_year, inception dates, code version,
                                    role ("portfolio", the default, or "monitor": shown for comparison, kept out of totals)
    <strategy_id>/daily.parquet     one row per UTC day
    <retired_id>/...                archive of an id that a new id took over from (manifest key "formerly"):
                                    left exactly as last published and no longer listed in index.json

daily.parquet columns
    date      Date      UTC day
    mode      String    "backtest", "paper" or "live"
    pnl       Float64   that day's PnL in the manifest currency (not cumulative, not a return)
    capital   Float64   market value of open positions at the close (money at risk); may be null
    n_trades  Int32     fills that day

Daily PnL is the unit because it adds up across strategies and re-bases to any date range.
The dashboard computes every statistic from `pnl`; a strategy never reports its own Sharpe.
"""
from __future__ import annotations

import datetime as dt
import io
import json

import fsspec
import polars as pl

CONTRACT_VERSION = 1
MODES = ("backtest", "paper", "live")
DAILY_SCHEMA = {"date": pl.Date, "mode": pl.String, "pnl": pl.Float64, "capital": pl.Float64, "n_trades": pl.Int32}
MANIFEST_KEYS = ("id", "name", "market", "currency", "days_per_year", "backtest_start", "paper_start", "description")


def validate_daily(df: pl.DataFrame) -> pl.DataFrame:
    missing = [c for c in DAILY_SCHEMA if c not in df.columns]
    if missing:
        raise ValueError(f"daily table is missing columns: {missing}")
    df = df.select([pl.col(c).cast(t) for c, t in DAILY_SCHEMA.items()]).sort("date")
    if df["date"].is_duplicated().any():
        raise ValueError("daily table has more than one row for a date")
    if df["pnl"].is_null().any() or not df["pnl"].is_finite().all():
        raise ValueError("daily table has missing or non-finite pnl")
    bad = set(df["mode"].unique()) - set(MODES)
    if bad:
        raise ValueError(f"unknown mode values: {bad}")
    return df


def validate_manifest(m: dict) -> dict:
    missing = [k for k in MANIFEST_KEYS if k not in m]
    if missing:
        raise ValueError(f"manifest is missing keys: {missing}")
    return m


def _join(root: str, *parts: str) -> str:
    return "/".join([root.rstrip("/"), *parts])


def write_bytes(uri: str, data: bytes) -> None:
    fs, path = fsspec.core.url_to_fs(uri)
    parent = path.rsplit("/", 1)[0]
    if parent:
        fs.makedirs(parent, exist_ok=True)
    with fs.open(path, "wb") as f:
        f.write(data)


def read_bytes(uri: str) -> bytes | None:
    fs, path = fsspec.core.url_to_fs(uri)
    if not fs.exists(path):
        return None
    with fs.open(path, "rb") as f:
        return f.read()


def write_parquet(uri: str, df: pl.DataFrame) -> None:
    buf = io.BytesIO()
    df.write_parquet(buf)
    write_bytes(uri, buf.getvalue())


def read_parquet(uri: str) -> pl.DataFrame | None:
    raw = read_bytes(uri)
    return None if raw is None else pl.read_parquet(io.BytesIO(raw))


def write_json(uri: str, obj: dict) -> None:
    write_bytes(uri, (json.dumps(obj, indent=2, default=str) + "\n").encode())


def check_append_only(old: pl.DataFrame | None, new: pl.DataFrame, tol: float = 0.01) -> None:
    """Published history must not change: every date already published keeps its mode and its PnL."""
    if old is None or old.height == 0:
        return
    j = old.select("date", pl.col("mode").alias("mode_old"), pl.col("pnl").alias("pnl_old")).join(new, on="date", how="left")
    gone = j.filter(pl.col("pnl").is_null())
    if gone.height:
        raise RuntimeError(f"{gone.height} published days would disappear, first {gone['date'][0]}")
    # a backtest row may become nothing else; a paper row must stay exactly as published
    changed = j.filter(((pl.col("pnl") - pl.col("pnl_old")).abs() > tol) | (pl.col("mode") != pl.col("mode_old")))
    if changed.height:
        raise RuntimeError(f"{changed.height} published days would change, first {changed['date'][0]}: "
                           f"{changed['pnl_old'][0]:.2f} -> {changed['pnl'][0]:.2f}. Re-run with --allow-restate only if this is intended.")


def published_through(root: str) -> dt.date | None:
    """The last day the results at `root` cover, or None when nothing has been published there."""
    raw = read_bytes(_join(root, "index.json"))
    through = None if raw is None else json.loads(raw).get("data_through")
    return dt.date.fromisoformat(through) if through else None


def check_not_backdated(old: pl.DataFrame | None, new: pl.DataFrame, through: dt.date | None, sid: str = "strategy") -> None:
    """A paper day is published in the run that first publishes that day, or never.

    A rule added later would otherwise get paper fills on days whose closes were already known when it was written.
    `through` is the last day the results covered before this run.
    """
    if through is None:
        return
    known = [] if old is None else old["date"].to_list()
    late = new.filter((pl.col("mode") != "backtest") & (pl.col("date") <= through) & ~pl.col("date").is_in(known))
    if late.height:
        raise RuntimeError(f"{sid}: paper days from {late['date'].min()} to {late['date'].max()} would be added after results through {through} "
                           f"were published without them. The rule was not live on those days: set its paper_start to {through + dt.timedelta(days=1)} or later.")


def check_carried_over(archive: pl.DataFrame | None, new: pl.DataFrame, former: str, tol: float = 1e-6) -> pl.DataFrame | None:
    """A strategy that took over from a retired id carries every paper or live day of that id unchanged.

    Returns the carried days (for the back-dating check), or None when the retired id has nothing at this root."""
    if archive is None:
        return None
    kept = archive.filter(pl.col("mode") != "backtest")
    j = kept.join(new, on="date", how="left", suffix="_new")
    gone = j.filter(pl.col("pnl_new").is_null())
    if gone.height:
        raise RuntimeError(f"{gone.height} paper days of {former} are missing from its successor, first {gone['date'][0]}")
    changed = j.filter((pl.col("mode") != pl.col("mode_new")) | ((pl.col("pnl") - pl.col("pnl_new")).abs() > tol)
                       | ((pl.col("capital") - pl.col("capital_new")).abs() > tol) | (pl.col("n_trades") != pl.col("n_trades_new")))
    if changed.height:
        raise RuntimeError(f"{changed.height} paper days of {former} would be carried over changed, first {changed['date'][0]}: "
                           f"pnl {changed['pnl'][0]:.6f} -> {changed['pnl_new'][0]:.6f}")
    return kept


def publish_strategy(root: str, manifest: dict, daily: pl.DataFrame, allow_restate: bool = False, through: dt.date | None = None,
                     carried_from: str | None = None) -> None:
    """`carried_from` names a retired id whose paper book this strategy continues. Its files at `root` are only read:
    every paper day it published must be in `daily` unchanged, and those days count as already published."""
    validate_manifest(manifest)
    daily = validate_daily(daily)
    uri = _join(root, manifest["id"], "daily.parquet")
    if carried_from == manifest["id"]:
        raise ValueError("a strategy cannot carry over its own id")
    if not allow_restate:
        old = read_parquet(uri)
        check_append_only(old, daily)
        carried = check_carried_over(read_parquet(_join(root, carried_from, "daily.parquet")), daily, carried_from) if carried_from else None
        frames = [x.select(list(DAILY_SCHEMA)) for x in (old, carried) if x is not None]
        known = pl.concat(frames) if frames else None
        check_not_backdated(known, daily, through, manifest["id"])
    write_parquet(uri, daily)
    write_json(_join(root, manifest["id"], "manifest.json"), manifest)


def prune_removed(root: str, keep: list[str], allow_restate: bool = False, archived: list[str] = ()) -> list[str]:
    """Delete the folders of strategies that were published before and are no longer in the portfolio.

    A strategy that already has paper or live days is only removed on purpose (--allow-restate):
    dropping it takes a real record out of the published results. Ids in `archived` (retired ids whose book a new id
    continues) are never deleted or changed: they only leave index.json.
    """
    raw = read_bytes(_join(root, "index.json"))
    if raw is None:
        return []
    gone = [s for s in json.loads(raw).get("strategies", []) if s not in keep and s not in archived]
    fs, path = fsspec.core.url_to_fs(root)
    for sid in gone:
        old = read_parquet(_join(root, sid, "daily.parquet"))
        if old is not None and (old["mode"] != "backtest").any() and not allow_restate:
            raise RuntimeError(f"{sid} has paper or live days; removing it needs --allow-restate")
        folder = path.rstrip("/") + "/" + sid
        if fs.exists(folder):
            fs.rm(folder, recursive=True)
    return gone


def publish_index(root: str, source: str, strategy_ids: list[str], summary: pl.DataFrame, updated_utc: str, data_through: str) -> None:
    write_parquet(_join(root, "backtest_summary.parquet"), summary)
    write_json(_join(root, "index.json"), {"contract_version": CONTRACT_VERSION, "source": source, "strategies": strategy_ids,
                                           "updated_utc": updated_utc, "data_through": data_through})
