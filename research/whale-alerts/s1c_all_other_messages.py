"""Stage 1c (no network): from the cached channel pages, every message that is not a transfer alert, any coin
(stablecoin mints and burns, dormant-address activations, and so on). Writes out/s1/other_messages.csv.gz.
Skips quietly without a cache."""
from __future__ import annotations

import csv
import gzip
import json
import os

import wa_common as C


def main():
    path = os.path.join(C.CACHE, "tg_messages.jsonl")
    if not os.path.exists(path):
        print("no cache, nothing written")
        return
    rows = []
    seen = set()
    with open(path) as f:
        for line in f:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m["id"] in seen or not m.get("utc"):
                continue
            seen.add(m["id"])
            t = C.parse_utc(m["utc"])
            if t < C.START or C.parse_alert(m["text"]) is not None:
                continue
            chain, tx = C.tx_of(m["links"])
            rows.append([m["id"], t.strftime("%Y-%m-%dT%H:%M:%SZ"), C.clean_line(m["text"].replace("\n", " | "))[:260], chain, tx])
    rows.sort()
    with gzip.open(os.path.join(C.OUT, "s1", "other_messages.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "utc", "text", "chain", "tx"])
        w.writerows(rows)
    print("messages that are not transfers:", len(rows))


if __name__ == "__main__":
    main()
