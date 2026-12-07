"""Checks that the indicators are the indicators they claim to be.

These exist because the old code produced numbers labelled RSI and MACD that
were not RSI and not MACD. A test that only checks "a number came out" would
have passed the old code too, so each case here pins a property that the real
definition has and the fabricated one did not.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import indicators  # noqa: E402


def test_rsi_extremes():
    up = [float(i) for i in range(1, 40)]
    down = [float(i) for i in range(40, 1, -1)]
    assert indicators.rsi_wilder(up) == 100.0
    assert indicators.rsi_wilder(down) == 0.0


def test_rsi_midpoint():
    # alternating +1/-1 gives equal average gain and loss, so RSI sits at 50
    series = [100.0]
    for i in range(40):
        series.append(series[-1] + (1.0 if i % 2 == 0 else -1.0))
    value = indicators.rsi_wilder(series)
    # alternating moves leave average gain and average loss close but not identical,
    # so the real RSI lands near 50, not at a fabricated 80 or 20
    assert 40.0 < value < 60.0, value


def test_rsi_is_bounded_and_needs_history():
    assert indicators.rsi_wilder([1.0, 2.0, 3.0]) is None  # fewer than 15 points
    series = [100 + (i % 7) for i in range(60)]
    value = indicators.rsi_wilder(series)
    assert value is not None and 0.0 <= value <= 100.0


def test_macd_of_flat_series_is_zero():
    flat = [50.0] * 60
    macd, signal, hist = indicators.macd(flat)
    assert abs(macd) < 1e-9 and abs(signal) < 1e-9 and abs(hist) < 1e-9


def test_macd_follows_direction():
    up = [100.0 + i for i in range(80)]
    down = [200.0 - i for i in range(80)]
    assert indicators.macd(up)[0] > 0
    assert indicators.macd(down)[0] < 0


def test_sma_matches_manual_mean():
    closes = [float(i) for i in range(1, 31)]
    assert indicators.sma(closes, 20) == sum(closes[-20:]) / 20
    assert indicators.sma(closes, 50) is None


def test_trend_uses_ordering_of_averages():
    rising = [100.0 + i for i in range(260)]
    falling = [400.0 - i for i in range(260)]
    assert indicators.trend_label(rising)[0] == "🟢🟢 صاعد قوي"
    assert indicators.trend_label(falling)[0] == "🔴 هابط"
    assert indicators.trend_label([1.0] * 10)[0] == "❓ بيانات غير كافية"


def test_atr_positive_and_aligned():
    closes = [100.0 + (i % 5) for i in range(40)]
    highs = [c + 1.0 for c in closes]
    lows = [c - 1.0 for c in closes]
    value = indicators.atr(highs, lows, closes, 14)
    assert value is not None and value > 0
    assert indicators.atr(highs[:10], lows[:10], closes[:10], 14) is None


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    print("all pass" if not failures else f"{failures} failed")
    sys.exit(1 if failures else 0)
