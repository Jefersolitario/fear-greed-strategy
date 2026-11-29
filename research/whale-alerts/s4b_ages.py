"""Stage 4b: how old were the coins? For every alert transaction, the block time of the transaction that created its
largest input. Writes out/s4/input_ages.csv (alert id, block time of the alert transaction, block time of the funding one).

Research only. Two hosts, about two requests a second each.
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import threading
import time

import wa_common as C

HOSTS = ("https://mempool.space/api", "https://blockstream.info/api")


def main():
    budget = float(os.environ.get("WA_BUDGET_MIN", "200")) * 60
    t0 = time.monotonic()
    os.makedirs(C.CACHE, exist_ok=True)
    rows = []
    directional = set()
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] == "BTC" and r["kind"] in ("to_exchange", "from_exchange"):
                directional.add(int(r["id"]))
    with gzip.open(os.path.join(C.OUT, "s4", "tx.jsonl.gz"), "rt") as f:
        for line in f:
            d = json.loads(line)
            if d["id"] in directional and d.get("prev") and d["prev"][0][0]:
                rows.append((d["id"], d.get("bt"), d["prev"][0][0]))
    cache_path = os.path.join(C.CACHE, "prev_times.jsonl")
    done: dict[str, int | None] = {}
    if os.path.exists(cache_path):
        with open(cache_path) as f:
            for line in f:
                try:
                    k, v = json.loads(line)
                    done[k] = v
                except ValueError:
                    pass
    todo = sorted({p for _, _, p in rows if p not in done})
    print(f"funding transactions: {len(todo)} to fetch, {len(done)} cached", flush=True)
    lock = threading.Lock()
    cache = open(cache_path, "a")
    left: list[str] = []
    stats = {}

    def worker(host, txs):
        g = C.PoliteGetter(min_interval=0.3)
        stats[host] = g.stats
        for i, txid in enumerate(txs):
            if time.monotonic() - t0 > budget:
                with lock:
                    left.extend(txs[i:])
                return
            try:
                r = g.get(f"{host}/tx/{txid}/status")
            except (C.Refused, RuntimeError) as e:
                with lock:
                    left.extend(txs[i:])
                stats[host]["note"] = f"stopped: {e}"
                return
            if r.status_code != 200:
                continue
            try:
                bt = r.json().get("block_time")
            except ValueError:
                continue
            with lock:
                done[txid] = bt
                cache.write(json.dumps([txid, bt]) + "\n")
                if len(done) % 1000 == 0:
                    cache.flush()
                    print(time.strftime("%H:%M:%S"), f"  funding transactions {len(done)}", flush=True)

    threads = [threading.Thread(target=worker, args=(h, todo[i::len(HOSTS)])) for i, h in enumerate(HOSTS)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if left and time.monotonic() - t0 < budget:
        alive = [h for h in HOSTS if "note" not in stats.get(h, {})]
        if alive:
            rest, left[:] = list(left), []
            worker(alive[0], rest)
    cache.close()
    with open(os.path.join(C.OUT, "s4", "input_ages.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "block_time", "largest_input_created"])
        for mid, bt, p in sorted(rows):
            w.writerow([mid, bt if bt is not None else "", done.get(p) if done.get(p) is not None else ""])
    meta = {"utc": C.now_iso(), "alerts": len(rows), "answered": sum(done.get(p) is not None for _, _, p in rows), "left": len(left), "http": stats}
    with open(os.path.join(C.OUT, "s4", "ages_meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
