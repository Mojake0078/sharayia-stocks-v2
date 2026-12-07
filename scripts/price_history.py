"""Daily price history for EGX names, stored in the repo.

Why this exists: the pipeline used to invent RSI, MACD and moving averages from
single-day snapshot fields. Indicators need a series. This module keeps one.

- Source: Yahoo Finance daily bars, EGX tickers use the .CA suffix.
- Storage: data/history/<SYMBOL>.csv with date,close (and high,low when present).
- Safety: a fetched series is only trusted when its last close is close to the
  price the pipeline already trusts for that stock. When the mapping is wrong
  (a different instrument behind the ticker) the series is rejected, not used.
"""

from __future__ import annotations

import csv
import json
import os
import urllib.request
from datetime import datetime, timezone

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5y&interval=1d"
HISTORY_DIR = os.path.join("data", "history")

# Tickers where the plain .CA suffix points at the wrong instrument.
# Filled only from evidence: a suffix is rejected automatically when its last
# close disagrees with our own price by more than MAX_GAP_PCT.
OVERRIDES: dict[str, str] = {}

MAX_GAP_PCT = 10.0
MIN_BARS = 60


def history_path(symbol: str) -> str:
    return os.path.join(HISTORY_DIR, f"{symbol.upper()}.csv")


def _fetch(symbol: str):
    ticker = OVERRIDES.get(symbol.upper(), f"{symbol.upper()}.CA")
    req = urllib.request.Request(YAHOO.format(ticker=ticker), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        payload = json.load(r)
    result = (payload.get("chart") or {}).get("result")
    if not result:
        return []
    res = result[0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    closes = q.get("close") or []
    highs = q.get("high") or []
    lows = q.get("low") or []
    out = []
    for i, t in enumerate(ts):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        out.append({
            "date": datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d"),
            "close": round(float(c), 4),
            "high": round(float(highs[i]), 4) if i < len(highs) and highs[i] is not None else "",
            "low": round(float(lows[i]), 4) if i < len(lows) and lows[i] is not None else "",
        })
    return out


def load(symbol: str) -> list[dict]:
    path = history_path(symbol)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(symbol: str, bars: list[dict]) -> None:
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(history_path(symbol), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "close", "high", "low"])
        w.writeheader()
        w.writerows(bars)


def refresh(symbol: str, trusted_price: float | None) -> tuple[list[dict], str]:
    """Fetch and store the series. Returns (bars, status).

    status is one of: ok, rejected_mismatch, fetch_failed_stored, fetch_failed_empty.
    """
    stored = load(symbol)
    try:
        fresh = _fetch(symbol)
    except Exception as exc:  # network, HTTP, parse
        if stored:
            return stored, f"fetch_failed_stored: {exc.__class__.__name__}"
        return [], f"fetch_failed_empty: {exc.__class__.__name__}"

    if len(fresh) < MIN_BARS:
        return (stored, "fetch_failed_stored: too_few_bars") if stored else ([], "fetch_failed_empty: too_few_bars")

    if trusted_price:
        last = fresh[-1]["close"]
        gap = abs(last - float(trusted_price)) / float(trusted_price) * 100
        if gap > MAX_GAP_PCT:
            # The ticker behind the suffix is not this stock. Never use it.
            return [], f"rejected_mismatch: last {last} vs {trusted_price} ({gap:.1f}%)"

    save(symbol, fresh)
    return fresh, "ok"


def refresh_universe(prices: dict[str, float]) -> dict[str, str]:
    """Refresh every symbol in the universe. Returns symbol -> status."""
    status = {}
    for symbol, price in prices.items():
        _, st = refresh(symbol, price)
        status[symbol] = st
    return status
