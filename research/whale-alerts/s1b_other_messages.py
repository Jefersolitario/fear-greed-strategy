"""Stage 1b (no network): from the cached channel pages, the Bitcoin messages that are not transfer alerts
(dormant-address activations and the like). Writes out/s1/btc_other_messages.csv.gz. Skips quietly without a cache."""
from __future__ import annotations

import csv
import gzip
import json
import os
import re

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
            text = C.clean_line(m["text"])
            if not re.search(r"[#$]BTC\b", text):
                continue
            chain, tx = C.tx_of(m["links"])
            rows.append([m["id"], t.strftime("%Y-%m-%dT%H:%M:%SZ"), text[:260], tx if chain == "bitcoin" else ""])
    rows.sort()
    with gzip.open(os.path.join(C.OUT, "s1", "btc_other_messages.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "utc", "text", "tx"])
        w.writerows(rows)
    print("other Bitcoin messages:", len(rows))


if __name__ == "__main__":
    main()
