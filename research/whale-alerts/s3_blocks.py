"""Stage 3 (best effort): how late is an alert? For a random sample of Bitcoin alerts, the confirmation time of the
transaction from a public block explorer. Writes out/s3/block_times.csv.

Research only. One request at a time, about two a second. If the explorer refuses, what was read so far is kept.
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import time

import numpy as np

import wa_common as C


def main():
    n_sample = int(os.environ.get("WA_BLOCK_SAMPLE", "2500"))
    os.makedirs(os.path.join(C.OUT, "s3"), exist_ok=True)
    rows = []
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] == "BTC" and len(r["tx"]) == 64:
                rows.append(r)
    rng = np.random.default_rng(C.SEED + 3)
    pick = [rows[i] for i in sorted(rng.choice(len(rows), size=min(n_sample, len(rows)), replace=False))] if rows else []
    g = C.PoliteGetter(min_interval=0.5)
    out, note = [], ""
    hosts = ["https://mempool.space/api/tx/{}/status", "https://blockstream.info/api/tx/{}/status"]
    host = 0
    t0 = time.monotonic()
    for r in pick:
        if time.monotonic() - t0 > 45 * 60:
            note = "time budget"
            break
        try:
            resp = g.get(hosts[host].format(r["tx"]))
        except C.Refused as e:
            if host + 1 < len(hosts):
                host += 1
                continue
            note = f"refused: {e}"
            break
        except RuntimeError as e:
            note = f"gave up: {e}"
            break
        if resp.status_code != 200:
            out.append([r["id"], r["utc"], r["kind"], "", "", resp.status_code])
            continue
        try:
            j = resp.json()
        except ValueError:
            continue
        out.append([r["id"], r["utc"], r["kind"], j.get("block_time", ""), j.get("block_height", ""), 200])
    with open(os.path.join(C.OUT, "s3", "block_times.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "alert_utc", "kind", "block_time", "block_height", "http"])
        w.writerows(out)
    meta = {"utc": C.now_iso(), "alerts_with_tx": len(rows), "sampled": len(pick), "answered": len(out), "note": note,
            "host_used": hosts[host].split("/")[2], "http": g.stats}
    with open(os.path.join(C.OUT, "s3", "meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
