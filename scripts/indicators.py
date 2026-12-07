"""Indicators computed from a real close series.

Every function here takes a list of closes (oldest first) and follows the
standard definition, so a number labelled RSI means what RSI means everywhere
else: Wilder's 14-period relative strength index, not a position-in-range score.
"""

from __future__ import annotations


def sma(closes: list[float], n: int, index: int | None = None) -> float | None:
    i = len(closes) - 1 if index is None else index
    if i + 1 < n:
        return None
    return sum(closes[i - n + 1:i + 1]) / n


def rsi_wilder(closes: list[float], n: int = 14) -> float | None:
    """Wilder's RSI over the whole series; returns the latest value."""
    if len(closes) < n + 1:
        return None
    gains = [0.0]
    losses = [0.0]
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        gains.append(max(ch, 0.0))
        losses.append(max(-ch, 0.0))
    avg_gain = sum(gains[1:n + 1]) / n
    avg_loss = sum(losses[1:n + 1]) / n
    for i in range(n + 1, len(closes)):
        avg_gain = (avg_gain * (n - 1) + gains[i]) / n
        avg_loss = (avg_loss * (n - 1) + losses[i]) / n
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def _ema_series(values: list[float], n: int) -> list[float]:
    k = 2.0 / (n + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def macd(closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9):
    """Returns (macd, signal, histogram) or None."""
    if len(closes) < slow + signal:
        return None
    fast_e = _ema_series(closes, fast)
    slow_e = _ema_series(closes, slow)
    line = [a - b for a, b in zip(fast_e, slow_e)]
    sig = _ema_series(line, signal)
    return line[-1], sig[-1], line[-1] - sig[-1]


def atr(highs: list[float], lows: list[float], closes: list[float], n: int = 14) -> float | None:
    if len(closes) < n + 1 or len(highs) != len(closes) or len(lows) != len(closes):
        return None
    trs = []
    for i in range(1, len(closes)):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr)
    if len(trs) < n:
        return None
    val = sum(trs[:n]) / n
    for tr in trs[n:]:
        val = (val * (n - 1) + tr) / n
    return val


def trend_label(closes: list[float]) -> tuple[str, float | None, float | None, float | None]:
    """Trend from real averages: strong up, up, mixed, down, or unknown."""
    ma20, ma50, ma200 = sma(closes, 20), sma(closes, 50), sma(closes, 200)
    if ma20 is None or ma50 is None:
        return "❓ بيانات غير كافية", ma20, ma50, ma200
    if ma200 is None:
        return ("🟢 صاعد" if ma20 > ma50 else "🔴 هابط"), ma20, ma50, ma200
    if ma20 > ma50 > ma200:
        return "🟢🟢 صاعد قوي", ma20, ma50, ma200
    if ma20 > ma50 and ma50 < ma200:
        return "🟡 متذبذب", ma20, ma50, ma200
    if ma20 < ma50 < ma200:
        return "🔴 هابط", ma20, ma50, ma200
    return "🟡 متذبذب", ma20, ma50, ma200
