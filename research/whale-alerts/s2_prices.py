"""Stage 2: prices. (a) Every 1-minute bar of BTCUSDT over the whole period, stored to the cent in out/s2/btc_1m.npz.
(b) For every Bitcoin alert, the 1-second price at fixed offsets from 10 minutes before to 10 minutes after the post,
in out/s2/btc_event_px_1s.csv.gz.

Research only. Public market data, paced at half of the published request limit.
"""
from __future__ import annotations

import bisect
import csv
import datetime as dt
import gzip
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import wa_common as C

SYMBOL = "BTCUSDT"
PAD = 600          # seconds kept on each side of an alert


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def read_alerts():
    out = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] == "BTC":
                t = int(C.parse_utc(r["utc"]).timestamp())
                out.append((int(r["id"]), t, r["kind"]))
    return out


def fetch_minutes(client, start_ms: int, end_ms: int, workers: int = 8):
    """Opens of every minute in [start_ms, end_ms). Gaps are filled with the previous close."""
    n = (end_ms - start_ms) // C.MIN
    op = np.full(n, np.nan)
    cl = np.full(n, np.nan)
    chunks = list(range(start_ms, end_ms, 1000 * C.MIN))

    def one(a):
        b = min(a + 1000 * C.MIN, end_ms)
        rows = client.klines(SYMBOL, "1m", a, b - C.MIN) or []
        for r in rows:
            i = (int(r[0]) - start_ms) // C.MIN
            if 0 <= i < n:
                op[i] = float(r[1])
                cl[i] = float(r[4])
        return len(rows)

    with ThreadPoolExecutor(workers) as ex:
        got = sum(ex.map(one, chunks))
    filled, gaps = C.forward_fill(op, fallback=cl)
    lead = int(np.argmax(np.isfinite(filled))) if np.isfinite(filled).any() else n
    if lead:
        filled[:lead] = filled[lead]
    return filled, {"bars": int(got), "minutes": int(n), "gaps_filled": int(gaps), "leading_missing": lead}


def merge_windows(times: list[int], pad: int = PAD, pad_after: int | None = None) -> list[list[int]]:
    """Merged half-open second ranges [a, b) that cover [t - pad, t + pad_after] for every t."""
    pad_after = pad if pad_after is None else pad_after
    out: list[list[int]] = []
    for t in sorted(times):
        a, b = t - pad, t + pad_after + 1
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def fetch_seconds(client, a: int, b: int) -> np.ndarray:
    """Closes of the 1-second bars that open at a .. b-1 (epoch seconds). Gaps are filled with the last close."""
    arr = np.full(b - a, np.nan)
    for s in range(a, b, 1000):
        e = min(s + 1000, b)
        for r in client.klines(SYMBOL, "1s", s * 1000, (e - 1) * 1000) or []:
            i = int(r[0]) // 1000 - a
            if 0 <= i < len(arr):
                arr[i] = float(r[4])
    return C.forward_fill(arr)[0]


def event_rows(client, alerts, cap_requests: int, workers: int = 8, budget_s: float = 1e9, offsets=C.OFFSETS):
    """One row per alert: the 1-second price at each offset. Directional alerts first if the cap binds."""
    before, after = -min(offsets), max(offsets)
    rng = np.random.default_rng(C.SEED + 2)
    directional = [a for a in alerts if a[2] in ("to_exchange", "from_exchange")]
    others = [a for a in alerts if a[2] not in ("to_exchange", "from_exchange")]
    chosen = list(directional)

    def n_requests(sel):
        return sum(-(-(b - a) // 1000) for a, b in merge_windows([t for _, t, _ in sel], before, after))

    order = rng.permutation(len(others))
    lo, hi = 0, len(others)
    if n_requests(chosen + others) <= cap_requests:
        chosen += others
    else:                                   # the largest random subset of the others that still fits
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if n_requests(chosen + [others[i] for i in order[:mid]]) <= cap_requests:
                lo = mid
            else:
                hi = mid - 1
        chosen += [others[i] for i in order[:lo]]
    windows = merge_windows([t for _, t, _ in chosen], before, after)
    starts = [w[0] for w in windows]
    by_win: dict[int, list] = {}
    for mid, t, kind in chosen:
        k = bisect.bisect_right(starts, t) - 1
        by_win.setdefault(k, []).append((mid, t))
    total = sum(-(-(b - a) // 1000) for a, b in windows)
    log(f"1-second windows: {len(chosen)} alerts of {len(alerts)}, {len(windows)} merged windows, {total} requests")
    t0 = time.monotonic()
    done = [0]

    def one(k):
        if time.monotonic() - t0 > budget_s:
            return []
        a, b = windows[k]
        arr = fetch_seconds(client, a, b)
        rows = []
        for mid, t in by_win.get(k, []):
            rows.append([mid, t] + [f"{arr[t + o - a]:.2f}" if np.isfinite(arr[t + o - a]) else "" for o in offsets])
        done[0] += 1
        if done[0] % 500 == 0:
            log(f"  windows {done[0]}/{len(windows)}")
        return rows

    with ThreadPoolExecutor(workers) as ex:
        out = [r for rows in ex.map(one, range(len(windows))) for r in rows]
    return sorted(out), {"alerts_requested": len(chosen), "alerts_total": len(alerts), "windows": len(windows),
                         "requests_planned": int(total), "rows": len(out)}


def main():
    budget = float(os.environ.get("WA_BUDGET_MIN", "150")) * 60
    cap = int(os.environ.get("WA_MAX_1S_REQUESTS", "90000"))
    t0 = time.monotonic()
    os.makedirs(os.path.join(C.OUT, "s2"), exist_ok=True)
    alerts = read_alerts()
    if not alerts:
        raise SystemExit("no Bitcoin alerts in out/s1/alerts.csv.gz")
    client = C.Binance()
    start_ms = int((C.START - dt.timedelta(days=62)).timestamp() * 1000)
    last_t = max(t for _, t, _ in alerts)
    end_day = dt.datetime.fromtimestamp(last_t, C.UTC).replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=63)
    now_day = dt.datetime.now(C.UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    end_ms = int(min(end_day, now_day).timestamp() * 1000)
    meta = {"utc": C.now_iso(), "run_id": os.environ.get("GITHUB_RUN_ID", ""), "git_sha": os.environ.get("GITHUB_SHA", ""),
            "symbol": SYMBOL, "minute_start_ms": start_ms, "minute_end_ms": end_ms, "offsets_s": list(C.OFFSETS)}
    try:
        opens, mmeta = fetch_minutes(client, start_ms, end_ms)
        C.save_minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"), start_ms, opens, mmeta)
        meta["minutes"] = mmeta
        log("minutes:", json.dumps(mmeta))
        rows, emeta = event_rows(client, alerts, cap, budget_s=budget - (time.monotonic() - t0))
        with gzip.open(os.path.join(C.OUT, "s2", "btc_event_px_1s.csv.gz"), "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "t"] + [("p_m%d" % -o) if o < 0 else ("p_p%d" % o) for o in C.OFFSETS])
            w.writerows(rows)
        meta["events"] = emeta
    except C.Refused as e:
        meta["refused"] = str(e)
        log("refused:", e)
    meta["http"] = client.stats
    meta["seconds_used"] = round(time.monotonic() - t0, 1)
    with open(os.path.join(C.OUT, "s2", "meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    log(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
