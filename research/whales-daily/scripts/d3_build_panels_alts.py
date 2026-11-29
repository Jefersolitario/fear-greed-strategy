"""Point-in-time (V) and last-file (L) signal panels for the altcoins, plus prices. No return is used.
usage: python -I d3_build_panels_alts.py <audit_alts_dir> <raw_dir> <out_dir>"""
import sys
from datetime import timedelta, datetime, timezone
from pathlib import Path
import numpy as np
import polars as pl
sys.path.insert(0, str(Path(__file__).parent))
from config import WINDOW, CLIP, EVENT_Q
from config_alts import *
from stats import rolling_prior

aud, raw, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)


def shares(df):
    """df: daily calendar, columns of BASE + SplyCur -> dict cohort -> share array."""
    s = {c: (df[col] / df["SplyCur"]).to_numpy() for c, col in BASE.items()}
    s["band"] = s["p01"] - s["p1"]
    return s


def point_signal(s, i):
    """Signal for row i from the 365 values before it. Returns (d1, d7, rz_d1, rz_d7, ev) or None."""
    if i < WINDOW + 8:
        return None
    d1 = s[1:] - s[:-1]; d1 = np.r_[np.nan, d1]
    d7 = np.r_[np.full(7, np.nan), s[7:] - s[:-7]]
    out = []
    for d in (d1, d7):
        w = d[i - WINDOW: i]
        if not (np.isfinite(w).all() and np.isfinite(d[i])):
            out.append(np.nan); continue
        med = np.median(w); mad = np.median(np.abs(w - med))
        z = (d[i] - med) / (1.4826 * mad) if mad > 0 else np.nan
        out.append(float(np.clip(z, -CLIP, CLIP)) if np.isfinite(z) else np.nan)
    w = np.abs(d1[i - WINDOW: i])
    ev = 0
    if np.isfinite(w).all() and np.isfinite(d1[i]):
        ev = int(np.sign(d1[i])) if abs(d1[i]) > np.quantile(w, EVENT_Q) else 0
    return d1[i], d7[i], out[0], out[1], ev


def calendarize(df):
    cal = pl.DataFrame({"date": pl.date_range(df["date"].min(), df["date"].max(), "1d", eager=True)})
    return cal.join(df, on="date", how="left")


for a in ASSETS:
    need = list(BASE.values()) + ["SplyCur"]
    # ---------- L: the last file ----------
    final = calendarize(pl.read_parquet(aud / f"{a}_final_wide.parquet").sort("date"))
    sh = shares(final)
    cols = {"date": final["date"]}
    for c in COHORTS_ALT:
        s = sh[c]
        d1 = np.r_[np.nan, s[1:] - s[:-1]]; d7 = np.r_[np.full(7, np.nan), s[7:] - s[:-7]]
        def rz(d):
            med = rolling_prior(d, WINDOW, lambda sw: np.median(sw, axis=1))
            mad = rolling_prior(d, WINDOW, lambda sw: np.median(np.abs(sw - np.median(sw, axis=1, keepdims=True)), axis=1))
            with np.errstate(divide="ignore", invalid="ignore"):
                z = (d - med) / (1.4826 * mad)
            z[~np.isfinite(z)] = np.nan
            return np.clip(z, -CLIP, CLIP)
        q = rolling_prior(np.abs(d1), WINDOW, lambda sw: np.quantile(sw, EVENT_Q, axis=1))
        ev = np.where(np.isnan(q) | np.isnan(d1), 0, np.where(np.abs(d1) > q, np.sign(d1), 0)).astype(np.int8)
        cols |= {f"rz_d1_{c}": rz(d1), f"rz_d7_{c}": rz(d7), f"ev_{c}": ev, f"d1_{c}": d1}
    L = pl.DataFrame(cols).filter(pl.col("date") <= LAST)
    L.write_parquet(out / f"{a}_panel_L.parquet")

    # ---------- V: every decision from the version that was public then ----------
    tails = pl.read_parquet(aud / f"{a}_vintage_tails.parquet")
    rows = []
    for (ct,), g in tails.group_by(["commit_time"], maintain_order=True):
        if any(c not in g.columns for c in need):
            continue
        g = g.select("date", *need).sort("date")
        complete = g.drop_nulls(need)
        if complete.height < WINDOW + 10:
            continue
        D = complete["date"].max()
        g = calendarize(g.filter(pl.col("date") <= D))
        s = shares(g); i = g.height - 1
        rec = {"date": D, "commit_time": ct}
        ok = True
        for c in COHORTS_ALT:
            r = point_signal(s[c], i)
            if r is None:
                ok = False; break
            rec |= {f"d1_{c}": r[0], f"rz_d1_{c}": r[2], f"rz_d7_{c}": r[3], f"ev_{c}": r[4]}
        if ok:
            rows.append(rec)
    V = pl.DataFrame(rows)
    # the deadline: 00:00 UTC of D+2 (the close of D+1)
    V = V.with_columns(deadline=(pl.col("date").cast(pl.Datetime("us", "UTC")) + pl.duration(days=2)))
    V = V.filter(pl.col("commit_time") <= pl.col("deadline")).sort("commit_time").group_by("date", maintain_order=True).last().sort("date")
    V = V.filter((pl.col("date") >= V_FIRST) & (pl.col("date") <= LAST))
    V.write_parquet(out / f"{a}_panel_V.parquet")
    n_days = (LAST - V_FIRST).days + 1
    # machinery check: V against L on the same days
    j = V.join(L, on="date", suffix="_L")
    mism = {c: int(((j[f"rz_d1_{c}"] - j[f"rz_d1_{c}_L"]).abs() > 1e-9).sum() + ((j[f"rz_d7_{c}"] - j[f"rz_d7_{c}_L"]).abs() > 1e-9).sum() + (j[f"ev_{c}"] != j[f"ev_{c}_L"]).sum()) for c in COHORTS_ALT}
    corr = {c: round(float(np.corrcoef(j[f"rz_d1_{c}"].fill_nan(0).fill_null(0), j[f"rz_d1_{c}_L"].fill_nan(0).fill_null(0))[0, 1]), 3) for c in COHORTS_ALT}
    print(f"{a}: V decision days {V.height} of {n_days} ({100 * V.height / n_days:.1f}%); V vs last-file mismatches (rz_d1 + rz_d7 + events): {mism}; corr rz_d1 V vs L: {corr}")
    for c in COHORTS_ALT:
        ev = V[f"ev_{c}"]; evL = L.filter(pl.col("date") >= V_FIRST)[f"ev_{c}"]
        dom = V.filter(pl.col(f"ev_{c}") != 0)["date"].dt.day()
        print(f"   {c:7s} V events {int((ev != 0).sum()):3d} (up {int((ev > 0).sum())}, down {int((ev < 0).sum())}); on calendar days 1-3: {int((dom <= 3).sum())} ({100 * (dom <= 3).mean():.0f}%); rz_d1 missing {V[f'rz_d1_{c}'].is_nan().sum() + V[f'rz_d1_{c}'].null_count()}")
    lfirst = L.drop_nulls("rz_d7_p01").filter(pl.col("rz_d7_p01").is_not_nan())["date"].min()
    # ---------- price ----------
    px = (pl.read_csv(raw / f"cm_{a}_2026-05-24.csv", columns=["time", "PriceUSD"], infer_schema_length=0)
          .with_columns(date=pl.col("time").str.slice(0, 10).str.to_date(), close=pl.col("PriceUSD").cast(pl.Float64, strict=False)).drop_nulls("close").select("date", "close").sort("date"))
    cal = pl.DataFrame({"date": pl.date_range(px["date"].min(), px["date"].max(), "1d", eager=True)})
    px = cal.join(px, on="date", how="left")
    old = pl.read_parquet(aud / f"{a}_final_wide.parquet").select("date", "PriceUSD").drop_nulls().join(px, on="date")
    rel = ((old["close"] / old["PriceUSD"]) - 1).abs()
    print(f"   price {px['date'].min()} .. {px['date'].max()}, missing days {px['close'].null_count()}; against the 2025-06 file: max rel diff {rel.max():.2e} on {old.height} days; L first usable signal day {lfirst}")
    px.write_parquet(out / f"{a}_price.parquet")
