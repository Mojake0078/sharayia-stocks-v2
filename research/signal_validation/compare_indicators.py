import json, urllib.request, concurrent.futures as cf, statistics

bd = json.load(open('data/bot_data.json'))
rows = {str(s['الرمز']).strip(): s for s in bd['stocks']}


def bars(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}.CA?range=3y&interval=1d"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = json.load(urllib.request.urlopen(req, timeout=15))
        r = d['chart']['result'][0]
        cl = [c for c in r['indicators']['quote'][0]['close'] if c is not None]
        return sym, cl
    except Exception:
        return sym, []


def rsi_wilder(cl, n=14):
    if len(cl) < n + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(cl)):
        ch = cl[i] - cl[i - 1]
        gains.append(max(ch, 0.0))
        losses.append(max(-ch, 0.0))
    ag = sum(gains[:n]) / n
    al = sum(losses[:n]) / n
    for i in range(n, len(gains)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
    if al == 0:
        return 100.0
    return 100 - 100 / (1 + ag / al)


def ema_series(vals, n):
    k = 2 / (n + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def macd(cl):
    if len(cl) < 35:
        return None
    e12, e26 = ema_series(cl, 12), ema_series(cl, 26)
    line = [a - b for a, b in zip(e12, e26)]
    sig = ema_series(line, 9)
    return line[-1], sig[-1], line[-1] - sig[-1]


res = {}
syms = list(rows.keys())
with cf.ThreadPoolExecutor(max_workers=10) as ex:
    for sym, cl in ex.map(bars, syms):
        if len(cl) >= 60:
            res[sym] = cl
print("symbols with >=60 bars:", len(res))

pairs = []
agree_ob = agree_os = 0
trend_n = trend_ok = 0
macd_bull_pipe = macd_bull_real = macd_both = 0
for sym, cl in res.items():
    r = rows[sym]
    pr, mr = r.get('RSI'), rsi_wilder(cl)
    if pr is not None and mr is not None:
        pairs.append((float(pr), float(mr)))
        if float(pr) >= 70 and mr >= 70:
            agree_ob += 1
        if float(pr) <= 30 and mr <= 30:
            agree_os += 1
    ma20 = sum(cl[-20:]) / 20
    ma50 = sum(cl[-50:]) / 50
    ma200 = sum(cl[-200:]) / 200 if len(cl) >= 200 else None
    real_up = ma20 > ma50 and (ma200 is None or ma50 > ma200)
    p_up = 'صاعد' in str(r.get('الاتجاه', ''))
    if p_up:
        trend_n += 1
        trend_ok += 1 if real_up else 0
    m = macd(cl)
    if m:
        pb = 'صاعد' in str(r.get('MACD_حالة', ''))
        if pb:
            macd_bull_pipe += 1
        if m[0] > m[1]:
            macd_bull_real += 1
        if pb and m[0] > m[1]:
            macd_both += 1

if pairs:
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    num = sum((a - mx) * (b - my) for a, b in pairs)
    den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
    print(f"RSI: pipeline mean {mx:.1f} vs real {my:.1f} | correlation {(num/den if den else 0):.2f} | n={len(pairs)}")
    print("  pipeline overbought(>=70):", sum(1 for a, _ in pairs if a >= 70),
          "| real overbought:", sum(1 for _, b in pairs if b >= 70))
    print("  pipeline oversold(<=30):", sum(1 for a, _ in pairs if a <= 30),
          "| real oversold:", sum(1 for _, b in pairs if b <= 30))
    print(f"  both overbought {agree_ob} | both oversold {agree_os}")
print(f"trend: pipeline 'صاعد' on {trend_n}; real MA20>MA50>MA200 on {trend_ok} ({100*trend_ok/max(trend_n,1):.0f}%)")
print(f"MACD: pipeline bullish {macd_bull_pipe} | real MACD>signal {macd_bull_real} | agree {macd_both}")
