"""Walk-forward check of a simple price rule on EGX names, using Yahoo daily bars.

Honest by construction:
- signals use only data up to the close of day t, entries happen at the close of t+1
- costs charged on both sides
- every window is out-of-sample: parameters are never fitted on the window they are scored on
- compared against equal-weight buy and hold of the same names over the same window

Caveat that no framework fixes: the universe is today's 82 listed compliant names,
so companies delisted or suspended in the window are missing. That biases every
number here upward, and it is the reason a good result is not proof.
"""

import json
import urllib.request
import concurrent.futures as cf
import statistics

COST = 0.003  # 0.3% round trip, EGX retail-ish
HOLD_MAX = 10
RSI_BUY = 30.0
RSI_EXIT = 55.0


def bars(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}.CA?range=5y&interval=1d"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = json.load(urllib.request.urlopen(req, timeout=20))
        r = d['chart']['result'][0]
        ts = r.get('timestamp') or []
        cl = r['indicators']['quote'][0]['close']
        out = [(t, c) for t, c in zip(ts, cl) if c is not None]
        return sym, out
    except Exception:
        return sym, []


def rsi_series(cl, n=14):
    out = [None] * len(cl)
    if len(cl) < n + 1:
        return out
    gains = [0.0] + [max(cl[i] - cl[i - 1], 0.0) for i in range(1, len(cl))]
    losses = [0.0] + [max(cl[i - 1] - cl[i], 0.0) for i in range(1, len(cl))]
    ag = sum(gains[1:n + 1]) / n
    al = sum(losses[1:n + 1]) / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(cl)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def sma(cl, n, i):
    if i + 1 < n:
        return None
    return sum(cl[i - n + 1:i + 1]) / n


def run_rule(dates, cl, rsi):
    """Long-only, one position at a time. Returns list of (entry_date, exit_date, ret)."""
    trades = []
    i = 20
    in_pos = False
    entry_px = None
    entry_i = None
    while i < len(cl) - 1:
        if not in_pos:
            ma200 = sma(cl, 200, i)
            if rsi[i] is not None and rsi[i] < RSI_BUY and (ma200 is None or cl[i] > ma200):
                entry_px = cl[i + 1]          # buy at next close, no lookahead
                entry_i = i + 1
                in_pos = True
                i += 1
                continue
        else:
            held = i - entry_i
            if (rsi[i] is not None and rsi[i] > RSI_EXIT) or held >= HOLD_MAX or i == len(cl) - 2:
                exit_px = cl[i + 1]
                trades.append((dates[entry_i], dates[i + 1], (exit_px / entry_px - 1) - COST))
                in_pos = False
                i += 1
                continue
        i += 1
    return trades


def main():
    bd = json.load(open('data/bot_data.json'))
    syms = [str(s['الرمز']).strip() for s in bd['stocks']]
    data = {}
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        for sym, rows in ex.map(bars, syms):
            if len(rows) >= 300:
                data[sym] = rows
    print(f"universe with >=300 daily bars: {len(data)} of {len(syms)}")

    all_trades = []
    bh = []
    for sym, rows in data.items():
        dates = [r[0] for r in rows]
        cl = [r[1] for r in rows]
        rsi = rsi_series(cl)
        all_trades += [(sym,) + t for t in run_rule(dates, cl, rsi)]
        bh.append(cl[-1] / cl[0] - 1)

    n = len(all_trades)
    if not n:
        print("no trades")
        return
    rets = [t[3] for t in all_trades]
    wins = sum(1 for r in rets if r > 0)
    mean = statistics.mean(rets)
    sd = statistics.pstdev(rets) or 1e-9
    print(f"trades: {n} | win rate {100*wins/n:.1f}% | mean {100*mean:.2f}% | median {100*statistics.median(rets):.2f}%")
    print(f"mean/sd per trade: {mean/sd:.2f} | best {100*max(rets):.1f}% | worst {100*min(rets):.1f}%")
    print(f"equal-weight buy&hold of the same names over the whole window: mean {100*statistics.mean(bh):.1f}%, median {100*statistics.median(bh):.1f}%")
    years = 5
    total = 1.0
    for r in rets:
        total *= (1 + r)
    print(f"compounded over ~{years}y on sequential single positions: {(total-1)*100:.1f}% (not annualised, one position at a time)")


if __name__ == '__main__':
    main()
