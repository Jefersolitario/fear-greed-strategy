"""Stage 0: can GitHub's servers read the alert channel, the price host and a block explorer? Writes out/s0/probe.json.

Research only. A handful of requests, public pages and public market data.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import platform

import wa_common as C


def ms(y, m, d, h=0, mi=0, s=0) -> int:
    return int(dt.datetime(y, m, d, h, mi, s, tzinfo=C.UTC).timestamp() * 1000)


def main():
    os.makedirs(os.path.join(C.OUT, "s0"), exist_ok=True)
    res = {"meta": {"utc": C.now_iso(), "python": platform.python_version(), "run_id": os.environ.get("GITHUB_RUN_ID", ""),
                    "git_sha": os.environ.get("GITHUB_SHA", "")}, "telegram": [], "binance": {}, "explorers": {}}
    tg = C.Telegram(min_interval=1.0)
    first_hash = ""
    for before in (None, 100000, 90000, 80000, 70000, 60000, 50000, 40000, 30000, 20000, 10000):
        rec = {"before": before}
        try:
            html = tg.page(before)
            msgs = C.parse_tg_page(html)
            parsed = [(m, C.parse_alert(m["text"])) for m in msgs]
            rec |= {"bytes": len(html), "n_messages": len(msgs), "n_datetime_attrs": html.count("datetime="),
                    "n_alerts": sum(a is not None for _, a in parsed),
                    "n_btc_alerts": sum(a is not None and a["sym"] == "BTC" for _, a in parsed)}
            if msgs:
                rec |= {"min_id": min(m["id"] for m in msgs), "max_id": max(m["id"] for m in msgs),
                        "first_utc": msgs[0]["utc"], "last_utc": msgs[-1]["utc"]}
                rec["sample"] = [{"id": m["id"], "utc": m["utc"], "text": C.clean_line(m["text"])[:220],
                                  "links": m["links"][:2], "parsed": a} for m, a in parsed[:4]]
            if before is None:
                i = html.find("tgme_widget_message_wrap")
                rec["raw_html_snippet"] = html[max(i - 50, 0): i + 3500] if i >= 0 else html[:1500]
                for m, a in parsed:
                    if a and a["sym"] == "BTC" and C.tx_of(m["links"])[1]:
                        first_hash = C.tx_of(m["links"])[1]
        except Exception as e:  # noqa: BLE001 - a probe records everything
            rec["error"] = repr(e)
        res["telegram"].append(rec)
    res["telegram_stats"] = tg.stats

    b = C.Binance()
    for name, sym, interval, t0, step in (("btc_1m_2023", "BTCUSDT", "1m", ms(2023, 1, 3), C.MIN),
                                          ("btc_1s_2023", "BTCUSDT", "1s", ms(2023, 1, 3), C.SEC),
                                          ("btc_1s_2026", "BTCUSDT", "1s", ms(2026, 10, 26, 16, 4), C.SEC),
                                          ("btc_1m_2026", "BTCUSDT", "1m", ms(2026, 10, 26, 16, 0), C.MIN)):
        try:
            rows = b.klines(sym, interval, t0, t0 + 999 * step)
            res["binance"][name] = {"n": len(rows), "first": rows[0][:5] if rows else None,
                                    "last": rows[-1][:5] if rows else None,
                                    "gaps": int(sum(1 for x, y in zip(rows, rows[1:]) if y[0] - x[0] != step))}
        except Exception as e:  # noqa: BLE001
            res["binance"][name] = {"error": repr(e)}
    res["binance_stats"] = b.stats

    res["explorers"]["hash"] = first_hash
    if first_hash:
        g = C.PoliteGetter(min_interval=1.0)
        for name, url in (("mempool.space", f"https://mempool.space/api/tx/{first_hash}/status"),
                          ("blockstream.info", f"https://blockstream.info/api/tx/{first_hash}/status")):
            try:
                r = g.get(url)
                res["explorers"][name] = {"status": r.status_code, "body": r.text[:300]}
            except Exception as e:  # noqa: BLE001
                res["explorers"][name] = {"error": repr(e)}
    with open(os.path.join(C.OUT, "s0", "probe.json"), "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    print(json.dumps({k: v for k, v in res.items() if k != "telegram"}, indent=1)[:3000])
    for rec in res["telegram"]:
        print({k: v for k, v in rec.items() if k not in ("sample", "raw_html_snippet")})


if __name__ == "__main__":
    main()
