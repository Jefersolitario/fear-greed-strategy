"""Stage 5: prices on the blockchain's clock. For every directional Bitcoin alert, the 1-second price at fixed offsets
around the block time of its transaction (and around the first-seen time where known). Writes
out/s5/btc_block_px_1s.csv.gz and out/s5/btc_firstseen_px_1s.csv.gz.
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import time

import s2_prices as S2
import wa_common as C

OFF = (-300, -120, -60, -10, 0, 5, 10, 30, 60, 120, 300, 600, 900)


def main():
    budget = float(os.environ.get("WA_BUDGET_MIN", "200")) * 60
    t0 = time.monotonic()
    os.makedirs(os.path.join(C.OUT, "s5"), exist_ok=True)
    kind = {}
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] == "BTC":
                kind[int(r["id"])] = r["kind"]
    block, first = [], []
    with gzip.open(os.path.join(C.OUT, "s4", "tx.jsonl.gz"), "rt") as f:
        for line in f:
            d = json.loads(line)
            k = kind.get(d["id"])
            if k is None:
                continue
            if d.get("bt"):
                block.append((d["id"], int(d["bt"]), k))
            if d.get("fs"):
                first.append((d["id"], int(d["fs"]), k))
    client = C.Binance()
    meta = {"utc": C.now_iso(), "offsets_s": list(OFF)}
    for name, ev in (("block", block), ("firstseen", first)):
        if not ev:
            continue
        try:
            rows, m = S2.event_rows(client, ev, int(os.environ.get("WA_MAX_1S_REQUESTS", "60000")), budget_s=budget - (time.monotonic() - t0), offsets=OFF)
        except C.Refused as e:
            meta[name] = {"refused": str(e)}
            break
        with gzip.open(os.path.join(C.OUT, "s5", f"btc_{name}_px_1s.csv.gz"), "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "t"] + [("p_m%d" % -o) if o < 0 else ("p_p%d" % o) for o in OFF])
            w.writerows(rows)
        meta[name] = m
    meta["http"] = client.stats
    with open(os.path.join(C.OUT, "s5", "meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
