"""First look at the right resolution, on a SMALL sample: 44 BTC alerts read from Whale Alert's public Telegram mirror
(messages 104114-104213, 22 to 26 Oct 2026), against every second in which BTC moved 0.4% or more within 60 s
(btc_triggers.csv.gz from the Bitcoin-shocks study, Binance 1-second closes). Descriptive, not a test.
usage: python -I f1_tracker_sample.py <alerts.csv> <btc_triggers.csv.gz> <price.parquet>"""
import csv, gzip, sys
from datetime import datetime, timedelta, timezone
import numpy as np
import polars as pl
al = list(csv.DictReader(open(sys.argv[1])))
for a in al:
    a["t"] = datetime.strptime(a["utc"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    a["btc"] = float(a["btc"]); a["usd"] = float(a["usd"]); a["px"] = a["usd"] / a["btc"]
    a["px_err_bps"] = 1e4 * 0.5 / a["btc"]                      # the amount is rounded to a whole coin
    ex_src, ex_dst = a["src"] != "unknown", a["dst"] != "unknown"
    a["kind"] = "to_exchange" if (ex_dst and not ex_src) else "from_exchange" if (ex_src and not ex_dst) else "unlabelled"
    a["dir"] = -1 if a["kind"] == "to_exchange" else 1 if a["kind"] == "from_exchange" else 0      # copy: deposit = sell, withdrawal = buy
tr = [(datetime.fromtimestamp(int(r["s_star_ms"]) / 1000, tz=timezone.utc), float(r["r60"]), float(r["price"])) for r in csv.DictReader(gzip.open(sys.argv[2], "rt"))]
lo, hi = al[0]["t"] - timedelta(hours=6), al[-1]["t"] + timedelta(hours=6)
trw = [x for x in tr if lo <= x[0] <= hi]
print("alerts: %d BTC alerts, %s .. %s UTC, %.0f BTC, %.2f bn USD" % (len(al), al[0]["utc"], al[-1]["utc"], sum(a["btc"] for a in al), sum(a["usd"] for a in al) / 1e9))
for k in ("to_exchange", "from_exchange", "unlabelled"):
    g = [a for a in al if a["kind"] == k]
    print("  %-13s %2d alerts, %6.0f BTC | venues: %s" % (k, len(g), sum(a["btc"] for a in g), dict(sorted({v: sum(1 for a in g if v in (a["src"], a["dst"])) for v in {x for a in g for x in (a["src"], a["dst"])} - {"unknown"}}.items()))))
print("fast moves (>= 0.4%% within 60 s) in the window: %d trigger seconds" % len(trw))
# cluster trigger seconds into episodes (gap > 10 min)
ep = []
for t, r, p in trw:
    if ep and (t - ep[-1][-1][0]).total_seconds() <= 600: ep[-1].append((t, r, p))
    else: ep.append([(t, r, p)])
for e in ep:
    big = max(e, key=lambda x: abs(x[1]))
    near = [a for a in al if abs((a["t"] - e[0][0]).total_seconds()) <= 3600]
    print("  episode %s .. %s UTC, largest 60-s move %+.2f%% at %s, price %.0f | BTC alerts within 60 min before: %d, after: %d" % (
        e[0][0].strftime("%m-%d %H:%M:%S"), e[-1][0].strftime("%H:%M:%S"), 100 * big[1], big[0].strftime("%H:%M:%S"), big[2],
        sum(1 for a in near if a["t"] <= e[0][0]), sum(1 for a in near if a["t"] > e[0][0])))
    for a in near:
        print("       alert %s  %5.0f BTC  %-13s %s -> %s  (%+.0f min from the move)" % (a["utc"][5:], a["btc"], a["kind"], a["src"], a["dst"], (a["t"] - e[0][0]).total_seconds() / 60))
for w in (5, 15, 60):
    after = sum(1 for a in al if any(0 <= (t - a["t"]).total_seconds() <= w * 60 for t, _, _ in trw))
    before = sum(1 for a in al if any(0 < (a["t"] - t).total_seconds() <= w * 60 for t, _, _ in trw))
    # base rate: share of all minutes in the alert days' trading hours that have a trigger within the next w minutes
    mins = [lo + timedelta(minutes=i) for i in range(int((hi - lo).total_seconds() // 60))]
    tsec = np.array(sorted(t.timestamp() for t, _, _ in trw))
    base = np.mean([np.any((tsec >= m.timestamp()) & (tsec <= m.timestamp() + w * 60)) for m in mins]) if len(tsec) else 0.0
    print("within %2d min: alerts followed by a fast move: %d of %d | alerts preceded by one: %d | share of random minutes followed by one: %.1f%% (expected %.1f alerts)" % (w, after, len(al), before, 100 * base, base * len(al)))
# crude drift from the prices stamped in the alerts themselves
print("crude drift from alert-stamped prices (each stamp is uncertain by 1 to 8 bps because amounts are rounded):")
for horizon in (30, 120):
    res = {"to_exchange": [], "from_exchange": [], "unlabelled": []}
    for i, a in enumerate(al):
        nxt = [b for b in al[i + 1:] if horizon <= (b["t"] - a["t"]).total_seconds() / 60 <= 3 * horizon]
        if nxt:
            res[a["kind"]].append(1e4 * (nxt[0]["px"] / a["px"] - 1))
    print("  next stamp %d to %d min later: " % (horizon, 3 * horizon) + " | ".join("%s n=%d mean %+.0f bps (sd %.0f)" % (k, len(v), np.mean(v) if v else float("nan"), np.std(v, ddof=1) if len(v) > 1 else float("nan")) for k, v in res.items()))
d = [(a["utc"], a["px"]) for a in al]
print("stamped price path: first %.0f (%s), min %.0f, max %.0f, last %.0f (%s)" % (d[0][1], d[0][0], min(x[1] for x in d), max(x[1] for x in d), d[-1][1], d[-1][0]))
px = pl.read_parquet(sys.argv[3]).filter(pl.col("date").is_between(pl.date(2026, 10, 21), pl.date(2026, 10, 27)))
print("daily closes 00:00 UTC next day:", {str(d_): round(c) for d_, c in zip(px["date"], px["close"])})
