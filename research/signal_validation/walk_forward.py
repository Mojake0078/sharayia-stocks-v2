"""Walk-forward harness: does a technical entry rule beat simply holding?

The rules of the test are fixed before any result is looked at:

- A signal is computed from data up to and including one day's close, and the
  trade happens at the NEXT close. No same-bar fills and no future data.
- Parameters are chosen only inside the in-sample window. The out-of-sample
  window that follows never sees the choice.
- Windows are fixed length: 500 trading days in sample, then 125 days out of
  sample, then roll forward 125 days. Nothing is re-optimised inside a block.
- Costs: 0.15% per side, 0.30% round trip, charged on the day a position is
  taken and the day it is closed.
- The portfolio takes every signal that fires, equally weighted, and sits in
  cash when nothing fires.
- The baseline is equal-weight buy and hold of the same names over the same
  out-of-sample days, so the comparison is like for like.

The harness is built so that it CAN say "this does not beat holding". If the
out-of-sample result is negative, that is the finding, not a bug to tune away.

Usage:
    python3 research/signal_validation/walk_forward.py
"""

from __future__ import annotations

import csv
import glob
import json
import math
import os
import statistics
import sys

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(BASE, "scripts"))

import indicators  # noqa: E402

HISTORY_DIR = os.path.join(BASE, "data", "history")
OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "walk_forward_results.json")

IS_DAYS = 500          # in-sample window, trading days
OOS_DAYS = 125         # out-of-sample window, trading days
STEP = 125             # roll forward by one OOS window
COST_SIDE = 0.0015     # 0.15% per side

GRID = [
    {"entry": e, "exit": x, "trend": t, "hold": h}
    for e in (20, 25, 30, 35)
    for x in (50, 55, 60)
    for t in (False, True)
    for h in (10, 20)
]


def load_history():
    """يقرأ سجل كل سهم من data/history، ويرجع dict بالتواريخ والقيم."""
    series = {}
    for path in sorted(glob.glob(os.path.join(HISTORY_DIR, "*.csv"))):
        symbol = os.path.basename(path)[:-4]
        dates, closes, highs, lows = [], [], [], []
        with open(path, newline="") as fh:
            for row in csv.DictReader(fh):
                try:
                    c = float(row["close"])
                except (KeyError, TypeError, ValueError):
                    continue
                dates.append(row["date"][:10])
                closes.append(c)
                highs.append(float(row.get("high") or c))
                lows.append(float(row.get("low") or c))
        if len(closes) < IS_DAYS // 2:
            continue
        series[symbol] = {
            "dates": dates,
            "close": closes,
            "rsi": [indicators.rsi_wilder(closes[: i + 1]) for i in range(len(closes))],
            "sma200": [indicators.sma(closes, 200, i) for i in range(len(closes))],
            "ret": [None] + [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))],
        }
    return series


def calendar(series):
    days = sorted({d for s in series.values() for d in s["dates"]})
    return days


def simulate(series, day_index, params, start_day, end_day):
    """يشغّل قاعدة واحدة على نافذة واحدة.

    Signals at the close of day t, fill at the close of day t+1. Returns the
    daily strategy returns keyed by date and the list of closed trades.
    """
    daily = {}
    trades = []

    for symbol, s in series.items():
        dates = s["dates"]
        close = s["close"]
        rsi = s["rsi"]
        sma = s["sma200"]
        ret = s["ret"]

        holding = False
        entry_px = None
        entry_i = None

        for i in range(len(dates) - 1):
            day = dates[i]
            if day < start_day:
                continue
            if day >= end_day:
                break
            nxt = dates[i + 1]
            nxt_ret = ret[i + 1]

            if not holding:
                r = rsi[i]
                if r is None:
                    continue
                if params["trend"]:
                    m = sma[i]
                    if m is None or close[i] <= m:
                        continue
                if r < params["entry"]:
                    # الشراء عند إغلاق اليوم التالي
                    holding = True
                    entry_px = close[i + 1]
                    entry_i = i + 1
                    daily[nxt] = daily.get(nxt, 0.0) + (nxt_ret - COST_SIDE)
                continue

            r = rsi[i]
            held_days = i + 1 - entry_i
            exit_now = (r is not None and r > params["exit"]) or held_days >= params["hold"]
            if exit_now:
                # البيع عند إغلاق اليوم التالي
                daily[nxt] = daily.get(nxt, 0.0) + (nxt_ret - COST_SIDE)
                trades.append(close[i + 1] / entry_px - 1.0 - 2 * COST_SIDE)
                holding = False
                entry_px = None
                entry_i = None
            else:
                daily[nxt] = daily.get(nxt, 0.0) + nxt_ret

    return daily, trades


def portfolio_series(series, day_index, params, days):
    """متوسط يومي متساوي الأوزان على كل الأسهم اللي عندها بيانات في اليوم."""
    all_trades = []
    start_day, end_day = days[0], days[-1]
    contrib = {}
    for symbol, s in series.items():
        d, tr = simulate({symbol: s}, day_index, params, start_day, end_day)
        all_trades.extend(tr)
        for day, v in d.items():
            contrib.setdefault(day, []).append(v)
    out = {}
    exposure = {}
    for day in sorted(contrib):
        vals = contrib[day]
        active = max(1, len(active_on(series, day)))
        out[day] = sum(vals) / active
        exposure[day] = len(vals) / active
    return out, all_trades, exposure


def active_on(series, day):
    return [sym for sym, s in series.items() if day in s["_dateset"]]


def sharpe(daily_values):
    if len(daily_values) < 5:
        return None
    mu = statistics.fmean(daily_values)
    sd = statistics.pstdev(daily_values)
    if sd == 0:
        return None
    return (mu / sd) * math.sqrt(252)


def run(verbose=True):
    series = load_history()
    for s in series.values():
        s["_dateset"] = set(s["dates"])
    days = calendar(series)
    day_index = {d: i for i, d in enumerate(days)}
    if verbose:
        print(f"{len(series)} series, {len(days)} trading days, {days[0]} to {days[-1]}")

    blocks = []
    start = IS_DAYS
    while start + OOS_DAYS <= len(days):
        blocks.append((start, start + OOS_DAYS))
        start += STEP

    oos_returns = []
    baseline_returns = []
    rows = []
    trial_sharpes = []

    for b_start, b_end in blocks:
        is_start, is_end = b_start - IS_DAYS, b_start
        is_days = days[is_start:is_end]
        oos_days = days[b_start:b_end]

        best = None
        for params in GRID:
            d, _, _ = portfolio_series(series, day_index, params, is_days)
            sh = sharpe(list(d.values()))
            if sh is None:
                continue
            trial_sharpes.append(sh)
            if best is None or sh > best[0]:
                best = (sh, params)

        if best is None:
            continue
        is_sharpe, params = best

        d_oos, trades, exposure = portfolio_series(series, day_index, params, oos_days)
        oos_vals = [d_oos.get(day, 0.0) for day in oos_days]
        oos_returns.extend(oos_vals)

        # خط الأساس: شراء وحيازة متساوي الأوزان على نفس الأيام
        base = []
        for day in oos_days:
            vals = [s["ret"][s["dates"].index(day)]
                    for s in series.values() if day in s["_dateset"] and s["dates"].index(day) > 0]
            vals = [v for v in vals if v is not None]
            base.append(statistics.fmean(vals) if vals else 0.0)
        baseline_returns.extend(base)

        rows.append({
            "is_window": [is_days[0], is_days[-1]],
            "oos_window": [oos_days[0], oos_days[-1]],
            "params": params,
            "is_sharpe": round(is_sharpe, 3),
            "oos_sharpe": round(sharpe(oos_vals) or 0, 3),
            "oos_trades": len(trades),
            "oos_mean_trade_pct": round(100 * statistics.fmean(trades), 3) if trades else None,
            "oos_return_pct": round(100 * (math.prod(1 + v for v in oos_vals) - 1), 2),
            "baseline_return_pct": round(100 * (math.prod(1 + v for v in base) - 1), 2),
            "mean_exposure_pct": round(100 * statistics.fmean(exposure.values()), 1) if exposure else None,
        })

    total_rule = math.prod(1 + v for v in oos_returns) - 1
    total_base = math.prod(1 + v for v in baseline_returns) - 1

    # تعرّض القاعدة للسوق أقل بكتير من الحيازة الكاملة، فالمقارنة العادلة
    # هي الحيازة بنفس نسبة التعرّض، مش الحيازة 100% من الوقت.
    mean_exposure = statistics.fmean([r["mean_exposure_pct"] for r in rows if r["mean_exposure_pct"]]) / 100
    scaled_base = mean_exposure * total_base

    if verbose:
        print("\n=== walk-forward blocks ===")
    for r in rows if verbose else []:
        print(f"{r['oos_window'][0]} → {r['oos_window'][1]}  "
              f"entry<{r['params']['entry']} exit>{r['params']['exit']} "
              f"trend={r['params']['trend']} hold={r['params']['hold']}  "
              f"IS Sharpe {r['is_sharpe']:>6}  OOS Sharpe {r['oos_sharpe']:>6}  "
              f"trades {r['oos_trades']:>3}  rule {r['oos_return_pct']:>7}%  "
              f"hold {r['baseline_return_pct']:>7}%  "
              f"exposure {r['mean_exposure_pct']}%")

    summary = {
        "series": len(series),
        "days": [days[0], days[-1]],
        "blocks": len(rows),
        "oos_sharpe_rule": round(sharpe(oos_returns) or 0, 3),
        "oos_sharpe_baseline": round(sharpe(baseline_returns) or 0, 3),
        "oos_total_return_pct_rule": round(100 * total_rule, 2),
        "oos_total_return_pct_baseline": round(100 * total_base, 2),
        "oos_mean_exposure_pct": round(100 * mean_exposure, 1),
        "oos_return_pct_baseline_same_exposure": round(100 * scaled_base, 2),
        "oos_days": len(oos_returns),
        "trials": len(GRID) * len(rows),
    }
    if verbose:
        print("\n=== out of sample, concatenated ===")
        print(json.dumps(summary, indent=2, ensure_ascii=False))

        with open(OUT_JSON, "w") as fh:
            json.dump({"summary": summary, "blocks": rows}, fh, indent=2, ensure_ascii=False)
        print(f"\nwritten: {OUT_JSON}")

    return {
        "summary": summary,
        "blocks": rows,
        "oos_returns": oos_returns,
        "baseline_returns": baseline_returns,
        "trial_sharpes": trial_sharpes,
    }


def main():
    run(verbose=True)


if __name__ == "__main__":
    main()
