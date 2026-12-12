"""Download Binance spot BTCUSDT daily closes, from Binance's first day (Aug 2017) to yesterday (UTC).

    python research/binance/fetch_binance_closes.py data/binance_btcusdt_history.csv

Uses Binance's public market-data endpoint (no key). A daily candle opens at 00:00 UTC on its date and closes at
00:00 UTC on the next day, so its close is the UTC close of its date. Only finished candles are written.
Run from GitHub Actions: the endpoint is not reachable from every network.
"""
from __future__ import annotations

import csv
import datetime as dt
import sys
import time

import requests

URL = "https://data-api.binance.vision/api/v3/klines"
HEADERS = {"User-Agent": "fear-greed-strategy"}
FIRST = dt.datetime(2017, 8, 1, tzinfo=dt.timezone.utc)
DAY_MS = 86_400_000


def get(session: requests.Session, params: dict) -> list:
    for attempt in range(5):
        r = session.get(URL, params=params, headers=HEADERS, timeout=30)
        if r.status_code in (418, 429, 500, 502, 503, 504) and attempt < 4:
            time.sleep(5 * 2 ** attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("unreachable")


def main(out: str) -> int:
    today = dt.datetime.now(dt.timezone.utc).date()
    end_ms = int(dt.datetime.combine(today, dt.time(), dt.timezone.utc).timestamp() * 1000) - 1   # last ms of yesterday
    start_ms = int(FIRST.timestamp() * 1000)
    rows: dict[dt.date, str] = {}
    s = requests.Session()
    while start_ms <= end_ms:
        batch = get(s, {"symbol": "BTCUSDT", "interval": "1d", "startTime": start_ms, "endTime": end_ms, "limit": 1000})
        if not batch:
            break
        for k in batch:       # [open time, open, high, low, close, volume, close time, ...]
            day = dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date()
            if k[6] < end_ms + 1 and day < today:
                rows[day] = k[4]
        start_ms = batch[-1][0] + DAY_MS
        time.sleep(0.5)
    days = sorted(rows)
    if not days:
        raise RuntimeError("Binance returned no candles")
    gaps = [d for a, d in zip(days, days[1:]) if (d - a).days != 1]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "close"])
        for d in days:
            w.writerow([d.isoformat(), repr(float(rows[d]))])
    print(f"{len(days)} days, {days[0]} to {days[-1]}, gaps before: {gaps or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "binance_btcusdt_history.csv"))
