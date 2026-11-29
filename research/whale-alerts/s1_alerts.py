"""Stage 1: the alert history. Walks Telegram's public preview of the channel back to 2023-01-01 and writes every
transfer alert to out/s1/alerts.csv.gz. Progress is kept in cache/ so a second run continues where the first stopped.

Research only. One request at a time, at most about 1.4 a second.
"""
from __future__ import annotations

import collections
import csv
import gzip
import json
import os
import time

import wa_common as C


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    budget = float(os.environ.get("WA_BUDGET_MIN", "150")) * 60
    t0 = time.monotonic()
    os.makedirs(C.CACHE, exist_ok=True)
    os.makedirs(os.path.join(C.OUT, "s1"), exist_ok=True)
    cache_path = os.path.join(C.CACHE, "tg_messages.jsonl")
    seen: dict[int, dict] = {}
    if os.path.exists(cache_path):
        with open(cache_path) as f:
            for line in f:
                try:
                    m = json.loads(line)
                    seen[m["id"]] = m
                except (ValueError, KeyError):
                    pass
        log(f"cache: {len(seen)} messages, ids {min(seen)}..{max(seen)}" if seen else "cache: empty")

    tg = C.Telegram(min_interval=0.7)
    pages = 0
    complete = False
    stop_reason = ""
    cache = open(cache_path, "a")

    def add(msgs):
        n = 0
        for m in msgs:
            if m["id"] not in seen and m["utc"]:
                seen[m["id"]] = m
                cache.write(json.dumps(m) + "\n")
                n += 1
        cache.flush()
        return n

    try:
        newest = C.parse_tg_page(tg.page(None))
        add(newest)
        if not seen:
            raise RuntimeError("the newest page has no messages")
        # the cache is contiguous from the top down to its smallest id (pages are always walked downwards)
        cursor = min(seen)
        oldest = min(C.parse_utc(m["utc"]) for m in seen.values())
        empty = 0
        while True:
            if oldest < C.START:
                complete, stop_reason = True, "reached 2023-01-01"
                break
            if time.monotonic() - t0 > budget:
                stop_reason = "time budget"
                break
            msgs = C.parse_tg_page(tg.page(cursor))
            pages += 1
            if not msgs:
                empty += 1
                if empty >= 3 or cursor <= 1:
                    complete, stop_reason = True, "no older messages"
                    break
                cursor = max(cursor - 20, 1)
                continue
            empty = 0
            add(msgs)
            new_min = min(m["id"] for m in msgs)
            dated = [C.parse_utc(m["utc"]) for m in msgs if m["utc"]]
            if dated:
                oldest = min(oldest, min(dated))
            if new_min >= cursor:
                complete, stop_reason = True, "no progress (start of channel)"
                break
            cursor = new_min
            if pages % 100 == 0:
                log(f"pages {pages}, messages {len(seen)}, cursor {cursor}, oldest {oldest:%Y-%m-%d %H:%M}")
    except C.Refused as e:
        stop_reason = f"refused: {e}"
        log(stop_reason)
    finally:
        cache.close()

    # ---- outputs ----
    rows, unparsed, by_sym, by_kind, names = [], [], collections.Counter(), collections.Counter(), collections.Counter()
    n_since = 0
    for mid in sorted(seen):
        m = seen[mid]
        t = C.parse_utc(m["utc"])
        if t < C.START:
            continue
        n_since += 1
        a = C.parse_alert(m["text"])
        if a is None:
            if " transferred from " in C.clean_line(m["text"]) and len(unparsed) < 40:
                unparsed.append({"id": mid, "text": C.clean_line(m["text"])[:200]})
            continue
        chain, tx = C.tx_of(m["links"])
        by_sym[a["sym"]] += 1
        if a["sym"] == "BTC":
            by_kind[a["kind"]] += 1
            names[(a["src"], a["src_kind"])] += 1
            names[(a["dst"], a["dst_kind"])] += 1
        rows.append([mid, t.strftime("%Y-%m-%dT%H:%M:%SZ"), a["sym"], f"{a['amount']:.8g}", f"{a['usd']:.0f}", a["src"], a["dst"],
                     a["src_kind"], a["dst_kind"], a["kind"], a["dir"], tx if a["sym"] == "BTC" else ""])
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "utc", "sym", "amount", "usd", "src", "dst", "src_kind", "dst_kind", "kind", "dir", "tx"])
        w.writerows(rows)
    with open(os.path.join(C.OUT, "s1", "btc_names.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "kind", "count"])
        for (name, kind), n in names.most_common():
            w.writerow([name, kind, n])
    all_t = [C.parse_utc(m["utc"]) for m in seen.values()]
    meta = {"utc": C.now_iso(), "run_id": os.environ.get("GITHUB_RUN_ID", ""), "git_sha": os.environ.get("GITHUB_SHA", ""),
            "complete": complete, "stop_reason": stop_reason, "pages_this_run": pages, "http": tg.stats,
            "messages_cached": len(seen), "id_min": min(seen) if seen else None, "id_max": max(seen) if seen else None,
            "oldest_utc": min(all_t).isoformat() if all_t else None, "newest_utc": max(all_t).isoformat() if all_t else None,
            "messages_since_start": n_since, "alerts": len(rows), "alerts_by_sym": dict(by_sym.most_common(25)),
            "btc_by_kind": dict(by_kind), "btc_with_tx": sum(1 for r in rows if r[2] == "BTC" and r[11]),
            "unparsed_transfer_lines": unparsed}
    with open(os.path.join(C.OUT, "s1", "meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    log(json.dumps({k: v for k, v in meta.items() if k != "unparsed_transfer_lines"}, indent=1))


if __name__ == "__main__":
    main()
