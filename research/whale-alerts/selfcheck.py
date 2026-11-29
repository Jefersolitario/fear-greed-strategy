"""Local checks, no network: parsers, classification, storage round trip, window merging, price extraction."""
import os
import tempfile

import numpy as np

import s2_prices as S2
import wa_common as C

PAGE = """
<section class="tgme_channel_history js-message_history">
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="whale_alert_io/104196" data-view="x">
 <div class="tgme_widget_message_bubble">
  <div class="tgme_widget_message_text js-message_text" dir="auto"><i class="emoji"><b>\U0001F6A8</b></i> 986 $BTC (79,273,844 USD) transferred from unknown wallet to Coinbase Institutional<br/><br/><a href="https://whale-alert.io/transaction/bitcoin/00aa11bb22cc33dd44ee55ff66aa77bb88cc99dd00ee11ff22aa33bb44cc55dd" target="_blank" rel="noopener">Details</a></div>
  <div class="tgme_widget_message_footer compact js-message_footer"><div class="tgme_widget_message_info short js-message_info"><span class="tgme_widget_message_views">9.1K</span><span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/whale_alert_io/104196"><time datetime="2026-10-26T16:04:35+00:00" class="time">16:04</time></a></span></div></div>
 </div></div></div>
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message js-widget_message" data-post="whale_alert_io/61000">
 <div class="tgme_widget_message_bubble">
  <div class="tgme_widget_message_text js-message_text" dir="auto">\U0001F6A8 \U0001F6A8 1,500 <a href="?q=%23BTC">#BTC</a> (38,000,000 USD) transferred from <a href="?q=%23Binance">#Binance</a> to unknown wallet<br/><br/>Tx: <a href="https://whale-alert.io/transaction/bitcoin/ffaa11bb22cc33dd44ee55ff66aa77bb88cc99dd00ee11ff22aa33bb44cc55dd">link</a></div>
  <div class="tgme_widget_message_footer"><a class="tgme_widget_message_date" href="https://t.me/whale_alert_io/61000"><time datetime="2023-03-01T10:00:07+00:00" class="time">10:00</time></a></div>
 </div></div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message js-widget_message" data-post="whale_alert_io/61001">
 <div class="tgme_widget_message_text js-message_text">Bitcoin Falls Toward $80,000 as ETF Outflows Pressure Price</div>
 <a class="tgme_widget_message_date" href="#"><time datetime="2023-03-01T10:05:00+00:00">10:05</time></a>
</div></div>
</section>
"""


def check_parsers():
    msgs = C.parse_tg_page(PAGE)
    assert [m["id"] for m in msgs] == [104196, 61000, 61001], msgs
    assert msgs[0]["utc"] == "2026-10-26T16:04:35+00:00"
    a = C.parse_alert(msgs[0]["text"])
    assert a == {"sym": "BTC", "amount": 986.0, "usd": 79273844.0, "src": "unknown wallet", "dst": "coinbase institutional",
                 "src_kind": "unknown", "dst_kind": "exchange", "kind": "to_exchange", "dir": -1}, a
    assert C.tx_of(msgs[0]["links"]) == ("bitcoin", "00aa11bb22cc33dd44ee55ff66aa77bb88cc99dd00ee11ff22aa33bb44cc55dd")
    b = C.parse_alert(msgs[1]["text"])
    assert (b["sym"], b["amount"], b["src"], b["dst"], b["kind"], b["dir"]) == ("BTC", 1500.0, "binance", "unknown wallet", "from_exchange", 1), b
    assert C.tx_of(msgs[1]["links"])[1].startswith("ffaa11")
    assert C.parse_alert(msgs[2]["text"]) is None
    cases = {
        "4,632,100,519,644 $PEPE (20,190,183 USD) transferred from #Poloniex to #HTX": ("PEPE", "inter_exchange", 0),
        "250,000,000 $USDC (250,083,625 USD) minted at USDC Treasury": None,
        "1,141 $BTC (91,229,936 USD) transferred from Coinbase Institutional to unknown new wallet": ("BTC", "from_exchange", 1),
        "134,055,284 $USDC (134,101,734 USD) transferred from #Aave to Unknown Whale 1": ("USDC", "unlabelled", 0),
        "3,500 $BTC (285,305,433 USD) transferred from unknown wallet to unknown new wallet": ("BTC", "unlabelled", 0),
        "999 $BTC (80,337,663 USD) transferred from unknown wallet to #Binance Details": ("BTC", "to_exchange", -1),
        "928 $BTC (75,436,661 USD) transferred from #OKEX to unknown wallet": ("BTC", "from_exchange", 1),
        "0.5 #BTC (10,000 USD) transferred from Mt. Gox to #Kraken": ("BTC", "to_exchange", -1),
        "20,000,000 #USDT (20,000,000 USD) transferred from #Binance to #CryptoCom": ("USDT", "inter_exchange", 0),
        "700 #BTC (20,000,000 USD) transferred from #GateIO to unknown wallet": ("BTC", "from_exchange", 1),
        "2,000 #BTC (120,000,000 USD) transferred from US Government to unknown wallet": ("BTC", "unlabelled", 0),
    }
    for text, want in cases.items():
        got = C.parse_alert(text)
        assert (got is None) == (want is None), (text, got)
        if want:
            assert (got["sym"], got["kind"], got["dir"]) == want, (text, got)
    assert C.entity_kind("#Coinbase") == "exchange" and C.entity_kind("Tether Treasury") == "other"
    assert C.ROUND_TRIP_BPS == 14.0


def check_storage():
    x = np.array([16500.01, 16500.02, 16499.5, 70000.0, 69999.99])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "m.npz")
        C.save_minutes(p, 1672531200000, x, {"a": 1})
        s, y = C.load_minutes(p)
    assert s == 1672531200000 and np.allclose(x, y, atol=1e-9), y
    a, n = C.forward_fill(np.array([np.nan, 1.0, np.nan, np.nan, 4.0]))
    assert n == 3 and np.isnan(a[0]) and a[1:].tolist() == [1.0, 1.0, 1.0, 4.0]
    op, n = C.forward_fill(np.array([10.0, np.nan, 12.0]), fallback=np.array([10.5, np.nan, 12.5]))
    assert n == 1 and op.tolist() == [10.0, 10.5, 12.0], op


def f(sec):
    return 30000.0 + (sec % 100000) * 0.01


class Fake:
    """Deterministic market: the price at second s is f(s). One 1-second bar is missing on purpose."""
    missing = {1_700_000_123}

    def __init__(self):
        self.calls = 0

    def klines(self, symbol, interval, start_ms, end_ms, limit=1000):
        self.calls += 1
        step = 1 if interval == "1s" else 60
        s0, s1 = start_ms // 1000, end_ms // 1000
        first = -(-s0 // step) * step
        rows = []
        for s in range(first, s1 + 1, step):
            if len(rows) >= limit:
                break
            if step == 1 and s in self.missing:
                continue
            rows.append([s * 1000, str(f(s)), "0", "0", str(f(s) if step == 1 else f(s + 59))])
        return rows


def check_prices():
    assert S2.merge_windows([1000, 1100, 5000], pad=600) == [[400, 1701], [4400, 5601]]
    cl = Fake()
    start = 1_699_999_980_000                       # a minute boundary
    op, meta = S2.fetch_minutes(cl, start, start + 2500 * 60_000, workers=3)
    assert meta["bars"] == 2500 and meta["gaps_filled"] == 0 and len(op) == 2500
    assert abs(op[7] - f(start // 1000 + 7 * 60)) < 1e-9
    t1, t2, t3 = 1_700_000_100, 1_700_000_400, 1_700_050_000
    alerts = [(1, t1, "to_exchange"), (2, t2, "from_exchange"), (3, t3, "unlabelled")]
    rows, emeta = S2.event_rows(Fake(), alerts, cap_requests=10_000, workers=2)
    assert emeta["rows"] == 3 and emeta["windows"] == 2, emeta
    by = {r[0]: r for r in rows}
    for mid, t, _ in alerts:
        for k, o in enumerate(C.OFFSETS):
            want = f(t + o) if (t + o) not in Fake.missing else f(t + o - 1)
            assert abs(float(by[mid][2 + k]) - want) < 0.006, (mid, o, by[mid][2 + k], want)
    # the cap keeps every directional alert and drops the others first
    rows, emeta = S2.event_rows(Fake(), alerts, cap_requests=2, workers=2)
    assert {r[0] for r in rows} == {1, 2}, rows


def check_chain():
    import s4_chain as S4
    tx = {"txid": "ab" * 32, "fee": 1500, "weight": 800, "status": {"confirmed": True, "block_height": 800000, "block_time": 1690000000},
          "vin": [{"txid": "11" * 32, "vout": 0, "prevout": {"scriptpubkey_address": "bc1qsender", "value": 60_000_000_000}},
                  {"txid": "22" * 32, "vout": 1, "prevout": {"scriptpubkey_address": "bc1qsender", "value": 40_000_000_000}},
                  {"txid": "33" * 32, "vout": 0, "prevout": {"scriptpubkey_address": "bc1qother", "value": 1_000_000}}],
          "vout": [{"scriptpubkey_address": "bc1qexchange", "value": 99_000_000_000}, {"scriptpubkey_address": "bc1qsender", "value": 1_000_998_500}]}
    d = S4.compact(tx)
    assert (d["ni"], d["no"], d["nia"], d["noa"], d["bt"], d["fee"]) == (3, 2, 2, 2, 1690000000, 1500), d
    assert d["in"][0] == ("bc1qsender", 100_000_000_000) and d["out"][0] == ("bc1qexchange", 99_000_000_000)
    assert d["prev"][0] == ["11" * 32, 60_000_000_000] and d["vi"] - d["vo"] == 1500
    rows, m = S2.event_rows(Fake(), [(1, 1_700_000_100, "to_exchange")], cap_requests=100, workers=1, offsets=(-300, 0, 5, 900))
    assert [abs(float(x) - f(1_700_000_100 + o)) < 0.006 for x, o in zip(rows[0][2:], (-300, 0, 5, 900))] == [True] * 4


def check_entities():
    import collections
    import d1_features as D1
    assert D1.alert_outputs([("x", 99_000_000_000), ("c", 1_000_000_000)], 990.0) == [("x", 99_000_000_000)]
    assert D1.alert_outputs([("a", 60_000_000_000), ("b", 40_000_000_000), ("c", 5)], 1000.0) == [("a", 60_000_000_000), ("b", 40_000_000_000)]
    assert D1.alert_outputs([("a", 60_000_000_000)], 1000.0) == []
    book = collections.defaultdict(set)
    k = "kraken"
    # 1) Kraken pays 1,000 BTC to X, change to K2
    w1 = {"dir": 1, "amount": 1000.0, "src": "kraken", "dst": "unknown wallet"}
    x1 = {"in": [("K1", 150_000_000_000)], "out": [("X", 100_000_000_000), ("K2", 49_999_000_000)]}
    fl, _, _ = D1.judge_and_learn(book, w1, x1, k)
    assert fl == {"link_same": 0, "link_other_exchange": 0, "round_trip": 0, "repeat_counterparty": 0, "dest_found": 1}, fl
    assert ("own", k) in book["K1"] and ("own", k) in book["K2"] and ("got", k) in book["X"]
    # 2) X sends the coins back to Kraken: the coins came from there
    d2 = {"dir": -1, "amount": 1000.0, "src": "unknown wallet", "dst": "kraken"}
    x2 = {"in": [("X", 100_000_000_000)], "out": [("K3", 99_999_000_000)]}
    fl, _, _ = D1.judge_and_learn(book, d2, x2, k)
    assert fl["round_trip"] == 1 and fl["link_same"] == 0, fl
    # 3) an "unknown" sender that is Kraken's own change address
    d3 = {"dir": -1, "amount": 400.0, "src": "unknown wallet", "dst": "kraken"}
    x3 = {"in": [("K2", 40_000_100_000)], "out": [("K4", 40_000_000_000)]}
    assert D1.judge_and_learn(book, d3, x3, k)[0]["link_same"] == 1
    # 4) Kraken pays a fresh address; then pays it again: a repeat receiver
    w4 = {"dir": 1, "amount": 500.0, "src": "kraken", "dst": "unknown wallet"}
    assert D1.judge_and_learn(book, w4, {"in": [("K3", 60_000_000_000)], "out": [("Y", 50_000_000_000), ("K5", 9_999_000_000)]}, k)[0]["repeat_counterparty"] == 0
    assert D1.judge_and_learn(book, w4, {"in": [("K5", 60_000_000_000)], "out": [("Y", 50_000_000_000), ("K6", 9_999_000_000)]}, k)[0]["repeat_counterparty"] == 1


if __name__ == "__main__":
    check_entities()
    check_chain()
    check_parsers()
    check_storage()
    check_prices()
    print("selfcheck ok")
