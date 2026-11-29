"""Stage 4: the blockchain itself. For every Bitcoin alert, its transaction from a public block explorer (Esplora
API: mempool.space and blockstream.info, alternating), kept in compact form in out/s4/tx.jsonl.gz: block time,
inputs and outputs with addresses and values. Also tries to read when the network first saw each transaction.

Research only. One request at a time per host, about two a second each. A refusing host is dropped, not worked around.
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
KEEP = 30          # addresses kept per side, largest first


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def compact(tx: dict) -> dict:
    """The parts of an Esplora transaction this study uses."""
    ins: dict[str, int] = {}
    prev = []
    for v in tx.get("vin", []):
        po = v.get("prevout") or {}
        a = po.get("scriptpubkey_address") or ("coinbase" if v.get("is_coinbase") else "?")
        ins[a] = ins.get(a, 0) + int(po.get("value") or 0)
        prev.append((int(po.get("value") or 0), v.get("txid", ""), a))
    outs: dict[str, int] = {}
    for v in tx.get("vout", []):
        a = v.get("scriptpubkey_address") or "?"
        outs[a] = outs.get(a, 0) + int(v.get("value") or 0)
    st = tx.get("status") or {}
    prev.sort(reverse=True)
    return {"tx": tx.get("txid", ""), "bt": st.get("block_time"), "bh": st.get("block_height"), "fee": tx.get("fee"),
            "w": tx.get("weight"), "ni": len(tx.get("vin", [])), "no": len(tx.get("vout", [])),
            "nia": len(ins), "noa": len(outs), "vi": sum(ins.values()), "vo": sum(outs.values()),
            "in": sorted(ins.items(), key=lambda kv: -kv[1])[:KEEP], "out": sorted(outs.items(), key=lambda kv: -kv[1])[:KEEP],
            "prev": [[p[1], p[0]] for p in prev[:3]]}


def main():
    budget = float(os.environ.get("WA_BUDGET_MIN", "200")) * 60
    t0 = time.monotonic()
    os.makedirs(C.CACHE, exist_ok=True)
    os.makedirs(os.path.join(C.OUT, "s4"), exist_ok=True)
    want = {}
    with gzip.open(os.path.join(C.OUT, "s1", "alerts.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["sym"] == "BTC" and len(r["tx"]) == 64:
                want[r["tx"]] = int(r["id"])
    other = os.path.join(C.OUT, "s1", "btc_other_messages.csv.gz")
    if os.path.exists(other):
        with gzip.open(other, "rt", newline="") as f:
            for r in csv.DictReader(f):
                if len(r["tx"]) == 64:
                    want.setdefault(r["tx"], int(r["id"]))
    cache_path = os.path.join(C.CACHE, "tx_compact.jsonl")
    done: dict[str, dict] = {}
    if os.path.exists(cache_path):
        with open(cache_path) as f:
            for line in f:
                try:
                    d = json.loads(line)
                    done[d["tx"]] = d
                except (ValueError, KeyError):
                    pass
    todo = [t for t in want if t not in done]
    log(f"transactions wanted {len(want)}, cached {len(done)}, to fetch {len(todo)}")
    lock = threading.Lock()
    cache = open(cache_path, "a")
    left: list[str] = []
    stats = {}

    def worker(host: str, txs: list[str]):
        g = C.PoliteGetter(min_interval=0.3)
        stats[host] = g.stats
        for i, txid in enumerate(txs):
            if time.monotonic() - t0 > budget:
                with lock:
                    left.extend(txs[i:])
                stats[host]["note"] = "time budget"
                return
            try:
                r = g.get(f"{host}/tx/{txid}")
            except (C.Refused, RuntimeError) as e:
                with lock:
                    left.extend(txs[i:])
                stats[host]["note"] = f"stopped: {e}"
                return
            if r.status_code != 200:
                continue
            try:
                d = compact(r.json())
            except ValueError:
                continue
            with lock:
                done[d["tx"]] = d
                cache.write(json.dumps(d) + "\n")
                if len(done) % 1000 == 0:
                    cache.flush()
                    log(f"  transactions {len(done)}/{len(want)}")

    threads = [threading.Thread(target=worker, args=(h, todo[i::len(HOSTS)])) for i, h in enumerate(HOSTS)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if left and time.monotonic() - t0 < budget:                 # one host stopped: the other finishes the rest
        alive = [h for h in HOSTS if "note" not in stats.get(h, {})]
        if alive:
            rest, left[:] = list(left), []
            worker(alive[0], rest)
    cache.close()

    # ---- when did the network first see the transaction? (mempool.space only; kept if it answers) ----
    seen_first: dict[str, int] = {}
    note_fs = ""
    g = C.PoliteGetter(min_interval=0.6)
    ids = [t for t in want if t in done]
    try:
        for i in range(0, len(ids), 40):
            if time.monotonic() - t0 > budget:
                note_fs = "time budget"
                break
            batch = ids[i:i + 40]
            r = g.get("https://mempool.space/api/v1/transaction-times", params=[("txId[]", t) for t in batch])
            if r.status_code != 200:
                note_fs = f"HTTP {r.status_code}"
                break
            arr = r.json()
            if not isinstance(arr, list) or len(arr) != len(batch):
                note_fs = "unexpected answer: " + r.text[:120]
                break
            for t, v in zip(batch, arr):
                if v:
                    seen_first[t] = int(v)
            if i == 0:
                log("first-seen probe:", arr[:8])
    except (C.Refused, RuntimeError, ValueError) as e:
        note_fs = f"stopped: {e}"

    with gzip.open(os.path.join(C.OUT, "s4", "tx.jsonl.gz"), "wt") as f:
        for txid in sorted(want, key=lambda t: want[t]):
            if txid in done:
                d = dict(done[txid])
                d["id"] = want[txid]
                if txid in seen_first:
                    d["fs"] = seen_first[txid]
                f.write(json.dumps(d, separators=(",", ":")) + "\n")
    meta = {"utc": C.now_iso(), "run_id": os.environ.get("GITHUB_RUN_ID", ""), "wanted": len(want), "have": sum(t in done for t in want),
            "left": len(left), "http": stats, "first_seen": {"have": len(seen_first), "note": note_fs, "http": g.stats},
            "seconds_used": round(time.monotonic() - t0, 1)}
    with open(os.path.join(C.OUT, "s4", "meta.json"), "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)
    log(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
