"""Filter search, step 1: one row of features per Bitcoin alert. No forward return is used here.

Every feature uses only what was knowable when the alert was posted (earlier alerts, the alert's own transaction,
prices before the post). Writes out/d/features.csv.gz and out/d/features_meta.json.
"""
from __future__ import annotations

import bisect
import collections
import csv
import datetime as dt
import gzip
import json
import os

import numpy as np

import p1_event_study as P
import wa_common as C

SWEEP_INPUT_ADDRS = 10      # a deposit collected from at least this many addresses is an exchange sweep
BATCH_OUTPUT_ADDRS = 10     # a withdrawal paid to at least this many addresses is a batch of customer payouts
LOT_WINDOW = 3600           # repeated lots: same labels, same amount within 1%, within this many seconds before
LOT_TOL = 0.01
FLAGS = ("rep_lot", "link_same", "link_other_exchange", "round_trip", "repeat_counterparty", "sweep", "batch", "returns_to_sender", "dest_found", "internal_any")


def alert_outputs(outs, amount_btc: float):
    """The outputs that are the alerted transfer: the ones whose value adds up to the alerted amount."""
    target = amount_btc * 1e8
    tol = max(0.6e8, 0.002 * target)
    for ad, v in outs:
        if abs(v - target) <= tol:
            return [(ad, v)]
    acc, tot = [], 0
    for ad, v in outs:                      # largest first
        acc.append((ad, v))
        tot += v
        if abs(tot - target) <= tol:
            return acc if len(acc) <= 8 else []
        if tot > target + tol:
            break
    return []


def judge_and_learn(book, a, x, venue_key):
    """Flags for one directional alert from the address book as it stood before the alert, then the book is updated.

    Tags: ("own", V) the address has acted as exchange V; ("got", V) it received an alerted withdrawal from V;
    ("gave", V) it sent an alerted deposit to V."""
    d = a["dir"]
    ins = [(ad, v) for ad, v in x["in"] if ad not in ("?", "coinbase")]
    outs = [(ad, v) for ad, v in x["out"] if ad != "?"]
    in_set = {ad for ad, _ in ins}
    dest = alert_outputs(outs, a["amount"])
    dest_set = {ad for ad, _ in dest}
    unl = in_set if d < 0 else dest_set
    tags = set().union(*(book[ad] for ad in unl if ad in book)) if unl else set()
    fl = {"link_same": int(("own", venue_key) in tags),
          "link_other_exchange": int(any(k == "own" and v != venue_key for k, v in tags)),
          "round_trip": int((("got", venue_key) in tags) if d < 0 else (("gave", venue_key) in tags)),
          "repeat_counterparty": int((("gave", venue_key) in tags) if d < 0 else (("got", venue_key) in tags)),
          "dest_found": int(bool(dest))}
    # learn, for later alerts only
    src_ex, dst_ex = C.entity_kind(a["src"]) == "exchange", C.entity_kind(a["dst"]) == "exchange"
    own_in = {t for ad in in_set if ad in book for t in book[ad] if t[0] == "own"}
    if src_ex:
        own_in.add(("own", C.entity_key(a["src"])))
        if len(outs) == 2 and len(dest) == 1:                      # one payee and the change, which stays with the exchange
            for ad, _ in outs:
                if ad not in dest_set:
                    book[ad].add(("own", C.entity_key(a["src"])))
        if not dst_ex:
            for ad in dest_set:
                book[ad].add(("got", C.entity_key(a["src"])))
    for ad in in_set:                                              # addresses spent together belong together
        book[ad] |= own_in
    if dst_ex:
        for ad in dest_set:
            book[ad].add(("own", C.entity_key(a["dst"])))
        if not src_ex:
            for ad in in_set:
                book[ad].add(("gave", C.entity_key(a["dst"])))
    return fl, in_set, dest_set


def load_tx():
    path = os.path.join(C.OUT, "s4", "tx.jsonl.gz")
    out = {}
    if os.path.exists(path):
        with gzip.open(path, "rt") as f:
            for line in f:
                d = json.loads(line)
                out[d["id"]] = d
    return out


def load_ages():
    path = os.path.join(C.OUT, "s4", "input_ages.csv")
    out = {}
    if os.path.exists(path):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                if r["block_time"] and r["largest_input_created"]:
                    out[int(r["id"])] = (int(r["block_time"]) - int(r["largest_input_created"])) / 86400.0
    return out


def main():
    os.makedirs(os.path.join(C.OUT, "d"), exist_ok=True)
    A = P.load_alerts(os.path.join(C.OUT, "s1", "alerts.csv.gz"))
    M = P.Minutes(os.path.join(C.OUT, "s2", "btc_1m.npz"))
    TX = load_tx()
    AGE = load_ages()
    t_all = [a["t"] for a in A]
    dir_idx = [i for i, a in enumerate(A) if a["dir"] != 0]
    dir_t = [A[i]["t"] for i in dir_idx]

    # ---- point-in-time address book: address -> exchange names it has been seen acting as ----
    book: dict[str, set] = collections.defaultdict(set)
    rows = []
    recent = collections.deque()          # (t, src, dst, amount) of earlier alerts within LOT_WINDOW
    size_hist: list[tuple[int, float]] = []
    lo = M.lo
    for i, a in enumerate(A):
        t = a["t"]
        d = a["dir"]
        src_ex, dst_ex = C.entity_kind(a["src"]) == "exchange", C.entity_kind(a["dst"]) == "exchange"
        venue = a["dst"] if d < 0 else (a["src"] if d > 0 else "")
        other = a["src"] if d < 0 else (a["dst"] if d > 0 else "")
        tm = dt.datetime.fromtimestamp(t, C.UTC)
        r = {"id": a["id"], "t": t, "kind": a["kind"], "dir": d, "usd": a["usd"], "amount": a["amount"], "src": a["src"], "dst": a["dst"],
             "venue": venue, "other_kind": C.entity_kind(other) if other else "", "other_name": other, "new_wallet": int("new" in other),
             "hour": tm.hour, "weekday": tm.weekday(), "year": tm.year}
        # clustering among directional alerts
        k = bisect.bisect_left(dir_t, t)
        r["gap_prev_s"] = (t - dir_t[k - 1]) if k > 0 else ""
        r["n_prev60"] = k - bisect.bisect_left(dir_t, t - 3600)
        # repeated lots (earlier alert, same labels, same amount within 1%)
        while recent and recent[0][0] < t - LOT_WINDOW:
            recent.popleft()
        r["rep_lot"] = int(any(s == a["src"] and e == a["dst"] and abs(am / a["amount"] - 1) <= LOT_TOL for _, s, e, am in recent))
        recent.append((t, a["src"], a["dst"], a["amount"]))
        # size against the previous 90 days of directional alerts
        if d != 0:
            past = [u for (tt, u) in size_hist if tt >= t - 90 * 86400]
            r["size_pct"] = round(float(np.mean(np.array(past) <= a["usd"])), 4) if len(past) >= 30 else ""
            size_hist.append((t, a["usd"]))
        else:
            r["size_pct"] = ""
        # net USD flow to exchanges over the previous 60 and 240 minutes, this alert included
        for w in (60, 240):
            j0 = bisect.bisect_left(dir_t, t - w * 60)
            j1 = bisect.bisect_right(dir_t, t)
            net = sum((-A[dir_idx[j]]["dir"]) * A[dir_idx[j]]["usd"] for j in range(j0, j1))
            r[f"netflow{w}_musd"] = round(net / 1e6, 1)
        # the market before the post
        m0 = int(M.idx(t // 60))
        for kmin in (10, 60, 240):
            r[f"pre{kmin}_bps"] = round(float(1e4 * (lo[m0] - lo[m0 - kmin])), 2) if 0 <= m0 - kmin and m0 < M.n else ""
        r["absvol60_bps"] = round(float(1e4 * np.abs(np.diff(lo[m0 - 60: m0 + 1])).sum()), 1) if m0 - 60 >= 0 and m0 < M.n else ""

        # ---- the transaction itself ----
        x = TX.get(a["id"])
        for key in ("bt", "fs", "ni", "no", "nia", "noa"):
            r[key] = x.get(key, "") if x else ""
        r["age_days"] = round(AGE[a["id"]], 2) if a["id"] in AGE else ""
        flags = {"link_same": 0, "link_other_exchange": 0, "round_trip": 0, "repeat_counterparty": 0, "dest_found": 0, "sweep": 0, "batch": 0, "returns_to_sender": 0}
        if x:
            outs = x["out"]
            in_addrs = {ad for ad, _ in x["in"]}
            back = sum(v for ad, v in outs if ad in in_addrs)
            r["share_back_to_sender"] = round(back / max(x["vo"], 1), 4)
            r["largest_out_share"] = round(outs[0][1] / max(x["vo"], 1), 4) if outs else ""
            r["alert_share_of_tx"] = round(a["amount"] * 1e8 / max(x["vo"], 1), 4)
            r["fee_sat_vb"] = round(x["fee"] / max(x["w"] / 4, 1), 2) if x.get("fee") is not None and x.get("w") else ""
            r["delay_s"] = (t - x["bt"]) if x.get("bt") else ""
            flags["returns_to_sender"] = int(bool(outs) and outs[0][0] in in_addrs)
            if d < 0:
                flags["sweep"] = int(x["nia"] >= SWEEP_INPUT_ADDRS)
            elif d > 0:
                flags["batch"] = int(x["noa"] >= BATCH_OUTPUT_ADDRS)
            if src_ex or dst_ex:
                fl, _, _ = judge_and_learn(book, a, x, C.entity_key(venue) if venue else "")
                if d != 0:
                    flags |= fl
        else:
            r |= {"share_back_to_sender": "", "largest_out_share": "", "alert_share_of_tx": "", "fee_sat_vb": "", "delay_s": ""}
        r |= flags
        r["has_tx"] = int(x is not None)
        r["internal_any"] = int(bool(flags["link_same"] or flags["round_trip"] or flags["sweep"] or flags["batch"] or flags["returns_to_sender"] or r["rep_lot"]))
        rows.append(r)

    keys = list(rows[0])
    with gzip.open(os.path.join(C.OUT, "d", "features.csv.gz"), "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    D = [r for r in rows if r["dir"] != 0]
    meta = {"utc": C.now_iso(), "alerts": len(rows), "directional": len(D), "with_tx": sum(r["has_tx"] for r in D), "with_age": sum(r["age_days"] != "" for r in D),
            "address_book_size": len(book),
            "flags_directional": {k: int(sum(r[k] for r in D)) for k in FLAGS},
            "flags_by_side": {side: {k: int(sum(r[k] for r in D if r["dir"] == s)) for k in FLAGS} | {"n": sum(1 for r in D if r["dir"] == s)}
                              for side, s in (("to_exchange", -1), ("from_exchange", 1))}}
    with open(os.path.join(C.OUT, "d", "features_meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
