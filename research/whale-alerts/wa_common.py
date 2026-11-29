"""Shared code for the Whale Alert intraday study.

Research only. Public pages and public market data, no API key, no account, no orders.
If a host refuses us (403, 451, 418, persistent 429) we record it and stop. Nothing is worked around.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import threading
import time

import numpy as np

UTC = dt.timezone.utc
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CACHE = os.path.join(HERE, "cache")
CHANNEL = "whale_alert_io"
START = dt.datetime(2023, 1, 1, tzinfo=UTC)
SEED = 20261129
SEC, MIN = 1_000, 60_000

# Costs in bps per side, fixed in PRESPEC.md: Binance USDS-M perpetuals, taker.
TAKER_FEE, HALF_SPREAD = 5.0, 2.0
ROUND_TRIP_BPS = 2 * (TAKER_FEE + HALF_SPREAD)

# Offsets in seconds from the alert at which the 1-second price is kept.
OFFSETS = (-600, -300, -120, -60, -30, -10, -5, 0, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600)

# Exchange names as Whale Alert writes them, lower case, without '#'. Fixed before any data was read.
EXCHANGES = frozenset({
    "binance", "binance us", "binance.us", "coinbase", "coinbase institutional", "coinbase prime", "kraken",
    "bitfinex", "okex", "okx", "huobi", "htx", "bitstamp", "gemini", "bybit", "kucoin", "bitflyer", "upbit",
    "bithumb", "crypto.com", "gate.io", "gate", "bittrex", "poloniex", "deribit", "bitmex", "korbit",
    "coincheck", "coinone", "mexc", "bitget", "whitebit", "hitbtc", "lbank", "bitkub", "luno", "bitbank",
    "bitvavo", "robinhood", "cex.io", "paribu", "btcturk", "bitmart", "bingx", "phemex", "coinex", "digifinex",
    "xt.com", "ftx", "bitso", "mercado bitcoin", "indodax", "coindcx", "wazirx", "zaif", "liquid", "bitpanda",
    "btc markets", "independent reserve", "coinspot", "bit2c", "bitbay", "zonda", "exmo", "bitrue",
    "ascendex", "bitmax", "hotbit", "probit", "coinw", "btse", "woo x", "backpack", "hyperliquid",
    "swissborg", "nobitex", "garantex", "bitopro", "max exchange", "maicoin", "tokocrypto", "pionex",
    "bullish", "lmax digital", "itbit", "blockchain.com", "cash app", "etoro", "revolut", "uphold",
})


def now_iso() -> str:
    return dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---- parsing ----------------------------------------------------------------------------------------------
_ALERT = re.compile(
    r"(?P<amt>\d[\d,]*(?:\.\d+)?)\s+[#$](?P<sym>[A-Za-z0-9]{2,12})\s+\((?P<usd>\d[\d,]*(?:\.\d+)?)\s+USD\)\s+"
    r"transferred\s+from\s+(?P<src>.+?)\s+to\s+(?P<dst>.+?)\s*$")
_TX = re.compile(r"whale-alert\.io/transaction/([a-z0-9\-]+)/([0-9a-fA-F]{16,})")


def clean_line(s: str) -> str:
    """Printable ASCII only, single spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^\x20-\x7E]", " ", s)).strip()


def norm_entity(name: str) -> str:
    return re.sub(r"\s+", " ", name.replace("#", " ")).strip().lower()


def entity_key(name: str) -> str:
    """Letters and digits only, so that '#CryptoCom' and 'Crypto.com' are the same name."""
    return re.sub(r"[^a-z0-9]", "", norm_entity(name))


EXCHANGE_KEYS = frozenset(re.sub(r"[^a-z0-9]", "", e) for e in EXCHANGES)


def entity_kind(name: str) -> str:
    n = norm_entity(name)
    if n.startswith("unknown") or n.startswith("multiple"):
        return "unknown"
    return "exchange" if entity_key(name) in EXCHANGE_KEYS else "other"


def alert_kind(src: str, dst: str) -> tuple[str, int]:
    s, d = entity_kind(src) == "exchange", entity_kind(dst) == "exchange"
    if d and not s:
        return "to_exchange", -1
    if s and not d:
        return "from_exchange", +1
    if s and d:
        return "inter_exchange", 0
    return "unlabelled", 0


def parse_alert(text: str) -> dict | None:
    """A transfer alert from the text of a message, or None."""
    for raw in text.split("\n"):
        line = clean_line(raw)
        if " transferred from " not in line:
            continue
        line = re.sub(r"\s+(Details|Tx:?|https?://\S+).*$", "", line)
        m = _ALERT.search(line)
        if not m:
            continue
        src, dst = m["src"].strip(), m["dst"].strip()
        kind, direction = alert_kind(src, dst)
        return {"sym": m["sym"].upper(), "amount": float(m["amt"].replace(",", "")),
                "usd": float(m["usd"].replace(",", "")), "src": norm_entity(src), "dst": norm_entity(dst),
                "src_kind": entity_kind(src), "dst_kind": entity_kind(dst), "kind": kind, "dir": direction}
    return None


def tx_of(links: list[str]) -> tuple[str, str]:
    for href in links:
        m = _TX.search(href or "")
        if m:
            return m[1], m[2].lower()
    return "", ""


def parse_tg_page(html: str) -> list[dict]:
    """Messages on one page of Telegram's public channel preview: id, post time (ISO, UTC), text, links."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for m in soup.select("div.tgme_widget_message[data-post]"):
        try:
            mid = int(m.get("data-post", "").rsplit("/", 1)[1])
        except (IndexError, ValueError):
            continue
        t = m.select_one("a.tgme_widget_message_date time[datetime]") or m.select_one("time[datetime]")
        texts = [d for d in m.select("div.tgme_widget_message_text")
                 if d.find_parent(class_="tgme_widget_message_reply") is None]
        links = [a.get("href", "") for a in (texts[-1].find_all("a") if texts else [])]
        if texts:                                  # hashtags are links inside the sentence: keep them inline,
            for br in texts[-1].find_all("br"):    # and turn only real line breaks into new lines
                br.replace_with("\n")
        txt = texts[-1].get_text("") if texts else ""
        out.append({"id": mid, "utc": t["datetime"] if t else "", "text": txt, "links": links})
    return out


def parse_utc(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


# ---- polite clients ---------------------------------------------------------------------------------------
class Refused(RuntimeError):
    """The host refused us. We record it and do not work around it."""


class PoliteGetter:
    """One request at a time, a minimum interval between requests, bounded retries."""

    UA = "Mozilla/5.0 (compatible; whale-alerts-research/1.0; public page reader for a study; GitHub Actions)"

    def __init__(self, min_interval: float = 0.7):
        import requests
        self._requests = requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": self.UA, "Accept-Language": "en"})
        self.min_interval = min_interval
        self.last = 0.0
        self.stats = {"calls": 0, "status": {}, "retries": 0}

    def get(self, url: str, params: dict | None = None, timeout: float = 30.0):
        n429 = 0
        last = ""
        for attempt in range(7):
            wait = self.min_interval - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                r = self.s.get(url, params=params, timeout=timeout)
            except self._requests.RequestException as e:
                self.stats["retries"] += 1
                last = repr(e)
                time.sleep(min(2 ** attempt, 30))
                continue
            self.stats["calls"] += 1
            self.stats["status"][str(r.status_code)] = self.stats["status"].get(str(r.status_code), 0) + 1
            if r.status_code == 200:
                return r
            if r.status_code in (403, 451):
                raise Refused(f"{url}: HTTP {r.status_code}")
            if r.status_code == 429:
                n429 += 1
                if n429 >= 4:
                    raise Refused(f"{url}: HTTP 429 four times")
                time.sleep(min(float(r.headers.get("Retry-After", "30")) + 1, 120))
                continue
            if r.status_code == 404:
                return r
            last = f"HTTP {r.status_code}"
            self.stats["retries"] += 1
            time.sleep(min(2 ** attempt, 30))
        raise RuntimeError(f"{url}: gave up after retries ({last})")


class Telegram(PoliteGetter):
    def page(self, before: int | None = None) -> str:
        r = self.get(f"https://t.me/s/{CHANNEL}", {"before": before} if before else None)
        return r.text


class Pacer:
    """Token bucket in request-weight units, shared by all threads."""

    def __init__(self, weight_per_min: float):
        self.rate = weight_per_min / 60.0
        self.capacity = max(20.0, weight_per_min / 12.0)
        self.tokens = self.capacity
        self.t = time.monotonic()
        self.lock = threading.Lock()
        self.pause_until = 0.0

    def acquire(self, weight: float) -> None:
        while True:
            with self.lock:
                now = time.monotonic()
                if now < self.pause_until:
                    wait = self.pause_until - now
                else:
                    self.tokens = min(self.capacity, self.tokens + (now - self.t) * self.rate)
                    self.t = now
                    if self.tokens >= weight:
                        self.tokens -= weight
                        return
                    wait = (weight - self.tokens) / self.rate
            time.sleep(min(max(wait, 0.01), 5.0))

    def pause(self, seconds: float) -> None:
        with self.lock:
            self.pause_until = max(self.pause_until, time.monotonic() + seconds)
            self.tokens = 0.0


class Binance:
    """Paced client for Binance's public market-data host (the one the Bitcoin-shocks study used)."""

    BASE = "https://data-api.binance.vision"
    UA = "whale-alerts-research/1.0 (public market data study; GitHub Actions; python-requests)"

    def __init__(self, weight_budget_per_min: int = 3000, published_limit: int = 6000):
        import requests
        self._requests = requests
        self.pacer = Pacer(weight_budget_per_min)
        self.published_limit = published_limit
        self.local = threading.local()
        self.lock = threading.Lock()
        self.stats = {"calls": 0, "status": {}, "retries": 0, "max_used_weight_1m": 0}
        self.refused = ""

    def _session(self):
        s = getattr(self.local, "s", None)
        if s is None:
            s = self._requests.Session()
            s.headers.update({"User-Agent": self.UA, "Accept": "application/json"})
            self.local.s = s
        return s

    def klines(self, symbol: str, interval: str, start_ms: int, end_ms: int, limit: int = 1000):
        """Bars with open time in [start_ms, end_ms]. Returns the parsed JSON list."""
        if self.refused:
            raise Refused(self.refused)
        params = {"symbol": symbol, "interval": interval, "startTime": int(start_ms), "endTime": int(end_ms),
                  "limit": limit}
        n429 = 0
        last = ""
        for attempt in range(8):
            self.pacer.acquire(2)
            try:
                r = self._session().get(self.BASE + "/api/v3/klines", params=params, timeout=30)
            except self._requests.RequestException as e:
                with self.lock:
                    self.stats["retries"] += 1
                last = repr(e)
                time.sleep(min(2 ** attempt, 30))
                continue
            with self.lock:
                self.stats["calls"] += 1
                self.stats["status"][str(r.status_code)] = self.stats["status"].get(str(r.status_code), 0) + 1
            used = r.headers.get("x-mbx-used-weight-1m")
            if used is not None:
                used = int(used)
                with self.lock:
                    self.stats["max_used_weight_1m"] = max(self.stats["max_used_weight_1m"], used)
                if used > 0.75 * self.published_limit:
                    self.pacer.pause(20)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 418):
                n429 += 1
                if r.status_code == 418 or n429 >= 3:
                    self.refused = f"klines: HTTP {r.status_code}"
                    raise Refused(self.refused)
                self.pacer.pause(float(r.headers.get("Retry-After", "60")) + 1)
                continue
            if r.status_code in (403, 451):
                self.refused = f"klines: HTTP {r.status_code}"
                raise Refused(self.refused)
            last = f"HTTP {r.status_code}"
            with self.lock:
                self.stats["retries"] += 1
            time.sleep(min(2 ** attempt, 30))
        raise RuntimeError(f"klines {params}: gave up after retries ({last})")


# ---- minute series, stored to the cent as integer differences ----------------------------------------------
def save_minutes(path: str, start_ms: int, opens: np.ndarray, meta: dict) -> None:
    cents = np.rint(np.asarray(opens, float) * 100).astype(np.int64)
    np.savez_compressed(path, start_ms=np.int64(start_ms), step_ms=np.int64(MIN), first=cents[:1],
                        diff=np.diff(cents).astype(np.int32), meta=json.dumps(meta))


def load_minutes(path: str) -> tuple[int, np.ndarray]:
    z = np.load(path)
    cents = np.concatenate([z["first"], z["first"][0] + np.cumsum(z["diff"].astype(np.int64))])
    return int(z["start_ms"]), cents / 100.0


def forward_fill(a: np.ndarray, fallback: np.ndarray | None = None) -> tuple[np.ndarray, int]:
    """Fill gaps with the last known value (from `fallback` when given, else from `a`). Returns (array, gaps)."""
    a = np.asarray(a, float).copy()
    miss = ~np.isfinite(a)
    if not miss.any():
        return a, 0
    src = a if fallback is None else np.asarray(fallback, float)
    idx = np.where(np.isfinite(src), np.arange(len(src)), -1)
    np.maximum.accumulate(idx, out=idx)
    prev = np.where(idx >= 0, src[np.maximum(idx, 0)], np.nan)
    shifted = np.concatenate([[np.nan], prev[:-1]]) if fallback is not None else prev
    a[miss] = shifted[miss]
    return a, int(miss.sum())
