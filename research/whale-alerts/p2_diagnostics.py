"""Post-hoc diagnostics for the intraday study. They explain results and add no test to the pre-specified families.
usage: python p2_diagnostics.py [path/to/btc_triggers.csv.gz]   -> out/p1/diagnostics.txt"""
import csv
import datetime as dt
import gzip
import os
import sys

import numpy as np

import p1_event_study as P
import wa_common as C

out_lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out_lines.append(s)


A = P.load_alerts(os.path.join(C.OUT, "s1", "alerts.csv.gz"))
M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
t = np.array([a["t"] for a in A], np.int64); d = np.array([a["dir"] for a in A], float); usd = np.array([a["usd"] for a in A])
src = np.array([a["src"] for a in A]); dst = np.array([a["dst"] for a in A]); kind = np.array([a["kind"] for a in A])
day = t // 86400; entry = M.idx(t // 60) + 1; directional = d != 0
yr = np.array([dt.datetime.fromtimestamp(int(x), C.UTC).year for x in t])


def line(label, m, Hs=(5, 15, 60)):
    parts = []
    for H in Hs:
        y = (d * M.ret(entry, entry + H))[m]
        parts.append(f"{H} min {np.nanmean(y):+6.2f} bps (t {P.day_t(y, day[m]):+5.2f})")
    say(f"  {label:<46s} n={int(m.sum()):5d} | " + " | ".join(parts))


say("=== G1. Copy-signed return by size of the alert (post hoc)")
dq = np.quantile(usd[directional], [0.5, 0.9, 0.99])
say("  USD size of directional alerts: median %.0fM, 90th pct %.0fM, 99th pct %.0fM, max %.0fM" % (dq[0] / 1e6, dq[1] / 1e6, dq[2] / 1e6, usd[directional].max() / 1e6))
line("below the median", directional & (usd < dq[0]))
line("median to 90th percentile", directional & (usd >= dq[0]) & (usd < dq[1]))
line("top 10%", directional & (usd >= dq[1]))
line("top 1%", directional & (usd >= dq[2]))

say("=== G2. Deposits to an exchange (copy = short), by venue and by year (post hoc)")
for v in ("binance", "coinbase", "coinbase institutional", "kraken", "bitfinex", "okex", "gemini", "robinhood"):
    line("to " + v, (d < 0) & (dst == v))
for y in (2023, 2024, 2025, 2026):
    line(f"to an exchange, {y}", (d < 0) & (yr == y))
say("=== G3. Withdrawals from an exchange (copy = long), by venue and by year (post hoc)")
for v in ("binance", "coinbase", "coinbase institutional", "kraken", "bitfinex", "okex", "gemini", "robinhood"):
    line("from " + v, (d > 0) & (src == v))
for y in (2023, 2024, 2025, 2026):
    line(f"from an exchange, {y}", (d > 0) & (yr == y))

say("=== G4. Distribution of the copy-signed return per trade, all directional alerts")
for H in (5, 15, 60):
    y = (d * M.ret(entry, entry + H))[directional]; y = y[np.isfinite(y)]
    say("  %2d min: sd %.1f bps | 5th pct %+.1f | 25th %+.1f | 75th %+.1f | 95th %+.1f | share above the 14 bps cost %.1f%% | share below -14 bps %.1f%%" % (
        H, y.std(), *np.quantile(y, [0.05, 0.25, 0.75, 0.95]), 100 * np.mean(y > 14), 100 * np.mean(y < -14)))

say("=== G5. Is the market more active after the alert than before it? Mean absolute move (bps), 1-second prices")
px = {}
with gzip.open(os.path.join(C.OUT, "s2", "btc_event_px_1s.csv.gz"), "rt", newline="") as f:
    rd = csv.reader(f); next(rd)
    for r in rd:
        px[int(r[0])] = [float(x) if x else np.nan for x in r[2:]]
col = {o: i for i, o in enumerate(C.OFFSETS)}
Pm = np.array([px.get(a["id"], [np.nan] * len(C.OFFSETS)) for a in A])
ab = lambda a, b: 1e4 * np.abs(np.log(Pm[:, col[b]] / Pm[:, col[a]]))
for name, m in (("directional", directional), ("unlabelled", kind == "unlabelled")):
    say("  %-12s 60 s before %.2f | 60 s after (t..t+60) %.2f | 5 min before %.2f | 5 min after %.2f | 10 min before %.2f | 10 min after %.2f" % (
        name, np.nanmean(ab(-60, 0)[m]), np.nanmean(ab(0, 60)[m]), np.nanmean(ab(-300, 0)[m]), np.nanmean(ab(0, 300)[m]), np.nanmean(ab(-600, 0)[m]), np.nanmean(ab(0, 600)[m])))

trig = sys.argv[1] if len(sys.argv) > 1 else ""
if trig and os.path.exists(trig):
    ts = np.array(sorted(int(r["s_star_ms"]) // 1000 for r in csv.DictReader(gzip.open(trig, "rt"))))
    span = (t >= ts[0] + 3600) & (t <= ts[-1] - 3600)
    m = directional & span
    say("=== G6. Fast moves (0.4 percent within 60 s) BEFORE the alert against after it (%d directional alerts)" % m.sum())
    for w in (5, 15, 60):
        i = np.searchsorted(ts, t[m], side="right"); after = (i < len(ts)) & (ts[np.minimum(i, len(ts) - 1)] <= t[m] + w * 60)
        j = np.searchsorted(ts, t[m], side="left") - 1; before = (j >= 0) & (ts[np.maximum(j, 0)] >= t[m] - w * 60)
        say("  within %2d min: before the alert %.2f%% | after the alert %.2f%%" % (w, 100 * before.mean(), 100 * after.mean()))

say("=== G7. The 44 alerts read by hand on 29 Nov (dates reconstructed) against the collected history")
p = os.path.join(os.path.dirname(C.HERE), "whales-daily", "data", "tracker", "whale_alert_btc_sample.csv")
if os.path.exists(p):
    byid = {a["id"]: a for a in A}
    n = ok_min = ok_amt = 0
    for r in csv.DictReader(open(p)):
        a = byid.get(int(r["message_id"]))
        if a is None:
            continue
        n += 1
        mine = dt.datetime.strptime(r["utc"], "%Y-%m-%d %H:%M").replace(tzinfo=C.UTC)
        real = dt.datetime.fromtimestamp(a["t"], C.UTC)
        ok_min += real.replace(second=0) == mine
        ok_amt += abs(a["amount"] - float(r["btc"])) < 0.5 and abs(a["usd"] - float(r["usd"])) < 1
    say(f"  found {n} of 44 by message id; date and minute identical: {ok_min}; amount and USD identical: {ok_amt}")

say("=== G8. Alerts per day and clustering")
dd = np.unique(day[directional], return_counts=True)[1]
gaps = np.diff(np.sort(t[directional]))
say("  directional alerts per active day: median %d, 90th pct %d, max %d | share of alerts within 60 s of the previous one: %.1f%%, within 10 min: %.1f%%" % (
    np.median(dd), np.quantile(dd, 0.9), dd.max(), 100 * np.mean(gaps <= 60), 100 * np.mean(gaps <= 600)))
with open(os.path.join(C.OUT, "p1", "diagnostics.txt"), "w") as f:
    f.write("\n".join(out_lines) + "\n")
