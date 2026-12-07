"""
Sharayia Stocks - TradingView Fetcher
سحب الأسعار من TradingView (واجهة JSON، من غير متصفح)

ليه TradingView؟
مباشر و EGXBot الاتنين بقوا بيحطوا صفحة تحقق أمني قدام أي سحب آلي،
فمفيش بيانات بترجع من السيرفر. TradingView عنده endpoint بسيط
(POST JSON) بيرد من أي IP من غير أي تحدي، وبيرجع السعر والإغلاق السابق
وأعلى وأدنى اليوم وحجم التداول وبيانات 52 أسبوع.

ملاحظة عن سعر الفتح:
عمود "open" في TradingView بيرجع نفس الإغلاق السابق لكل الأسهم
اللي اتجربت (9 أسهم)، فمش بنعتمد عليه كسعر فتح. بنسيبه None وبنسجل
الإغلاق السابق من change_abs اللي مطابق للأسعار الحقيقية بالقرش.
"""

import requests
import pandas as pd
from datetime import datetime, time

from config import CAIRO_TZ


# نسبة فشل فوقها بنطلع تحذير واضح بدل ما نكمل بهدوء
NULL_PRICE_WARN_RATIO = 0.80

SCAN_URL = "https://scanner.tradingview.com/egypt/scan"
EXCHANGE_PREFIX = "EGX:"

COLUMNS = [
    "close",                        # السعر
    "open",                         # مش موثوق (بيساوي الإغلاق السابق)
    "high",                         # أعلى اليوم
    "low",                          # أدنى اليوم
    "change",                       # % التغير
    "change_abs",                   # التغير بالقيمة
    "volume",                       # حجم التداول
    "price_52_week_high",
    "price_52_week_low",
    "market_cap_basic",
    "earnings_per_share_basic_ttm",
    "dividend_yield_recent",
    "price_earnings_ttm",
    "Value.Traded",                  # قيمة التداول بالجنيه (سيولة بالفلوس مش بالأسهم)
    "average_volume_10d_calc",       # متوسط حجم التداول 10 جلسات
    "description",                  # الاسم الرسمي من TradingView (أدق من السحب من الصفحة)
]

# آخر وقت تداول في البورصة المصرية (بتوقيت القاهرة)
MARKET_CLOSE = time(14, 30)

REQUEST_TIMEOUT = 30


def _last_market_time():
    """آخر لحظة بيانات حقيقية: دلوقتي، أو 2:30 لو السوق قفل."""
    now = datetime.now(CAIRO_TZ)
    if now.time() > MARKET_CLOSE:
        return now.replace(hour=MARKET_CLOSE.hour, minute=MARKET_CLOSE.minute,
                           second=0, microsecond=0)
    return now


def _fetch_raw(codes):
    """نداء واحد لكل الأسهم — TradingView بيقبل قائمة كبيرة في طلب واحد."""
    tickers = [f"{EXCHANGE_PREFIX}{c}" for c in codes]

    payload = {
        "symbols": {"tickers": tickers, "query": {"types": []}},
        "columns": COLUMNS,
    }

    resp = requests.post(
        SCAN_URL,
        json=payload,
        timeout=REQUEST_TIMEOUT,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; sharayia-stocks/1.0)",
            "Content-Type": "application/json",
        },
    )
    resp.raise_for_status()
    data = resp.json()

    rows = {}
    for item in data.get("data", []):
        symbol = item.get("s", "")
        code = symbol.split(":", 1)[-1]
        rows[code] = dict(zip(COLUMNS, item.get("d", [])))

    return rows


def fetch_all_tradingview(df_result):
    """
    يسحب بيانات كل الأسهم من TradingView.
    Returns: DataFrame بنفس أعمدة fetch_egxbot عشان process.py ميفرقش.
    """
    codes = df_result["الرمز"].astype(str).tolist()
    print(f"📊 Fetching {len(codes)} stocks from TradingView...")

    rows = {}
    error = None

    try:
        rows = _fetch_raw(codes)
    except Exception as e:
        error = str(e)
        print(f"⚠️ TradingView request failed: {e}")

    stamp = _last_market_time().strftime("%Y-%m-%d %H:%M")

    all_results = []
    for code in codes:
        r = rows.get(code, {})

        price = r.get("close")
        change_abs = r.get("change_abs")
        prev_close = None
        if price is not None and change_abs is not None:
            prev_close = round(float(price) - float(change_abs), 2)

        all_results.append({
            "الرمز": code,
            "الاسم_الرسمي": r.get("description"),
            "السعر_EGXBot": price,
            "% التغير_EGXBot": r.get("change"),
            "آخر_تحديث_EGXBot": stamp if price is not None else None,
            "التقييم_الفني": None,
            "الافتتاح": None,          # TradingView مبيوفرش فتح موثوق للبورصة المصرية
            "الأعلى": r.get("high"),
            "الأدنى": r.get("low"),
            "إغلاق_سابق": prev_close,
            "حجم_التداول": r.get("volume"),
            "قيمة_التداول": r.get("Value.Traded"),
            "متوسط_الحجم_10": r.get("average_volume_10d_calc"),
            "القيمة_السوقية": r.get("market_cap_basic"),
            "مكرر_الربحية": r.get("price_earnings_ttm"),
            "ربحية_السهم": r.get("earnings_per_share_basic_ttm"),
            "عائد_التوزيع": r.get("dividend_yield_recent"),
            "أعلى_52أسبوع": r.get("price_52_week_high"),
            "أدنى_52أسبوع": r.get("price_52_week_low"),
            "أقرب_دعم_EGXBot": None,
            "أقرب_مقاومة_EGXBot": None,
            "error": error if not rows else None,
        })

    df = pd.DataFrame(all_results)

    # ========================================================
    # تحذير واضح لو المصدر رجع فاضي — ممنوع الفشل الهادي
    # ========================================================
    total = len(df)
    if total:
        missing = int(df["السعر_EGXBot"].isna().sum())
        ratio = missing / total

        if ratio >= NULL_PRICE_WARN_RATIO:
            print("")
            print("!" * 70)
            print(f"⚠️  TRADINGVIEW WARNING: {missing}/{total} سهم رجع بدون سعر ({ratio:.0%})")
            if error:
                print(f"⚠️  آخر خطأ: {error}")
            print("⚠️  التقرير هيكمل بأسعار ناقصة. راجع scripts/fetch_tradingview.py.")
            print("!" * 70)
            print("")
        elif missing:
            print(f"⚠️ TradingView: {missing}/{total} سهم بدون سعر ({ratio:.0%})")

    return df


if __name__ == "__main__":
    print("🧪 Testing TradingView fetcher...")
    test = pd.DataFrame({"الرمز": ["COMI", "BIOC", "ETEL"]})
    print(fetch_all_tradingview(test).to_string(index=False))
