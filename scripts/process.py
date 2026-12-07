"""
Sharayia Stocks - Processing
الدمج + الحسابات + الإشارات + المؤشرات الفنية + ATR ووقف الخسارة
"""

import json
import os

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config import CAIRO_TZ, DATA_DIR, MIN_AVG_TURNOVER_EGP
import price_history
import indicators


# ============================================================
# السعر المعتمد + مستوى الثقة
# ============================================================

def pick_price(row):
    """
    السعر المعتمد من EGXBot وحده.

    مباشر اتشال كمصدر للأسعار في ديسمبر 2026: الصفحة اتغيّرت وبعدها الموقع
    بقى بيحط تحقق أمني قدام أي سحب آلي، فمفيش سعر تاني يتقارن بيه.
    مستوى الثقة هنا بيوصف جودة بيانات EGXBot نفسها، مش وجود مصدر تاني.
    """
    egx = row.get("السعر_EGXBot")

    if egx is None or pd.isna(egx) or egx <= 0:
        return pd.Series({
            "السعر_المعتمد": None,
            "مستوى_الثقة": "❌ فشل",
            "المصدر_المعتمد": "—",
        })

    return pd.Series({
        "السعر_المعتمد": egx,
        "مستوى_الثقة": "🟢 عالية",
        "المصدر_المعتمد": "EGXBot",
    })


def derive_prev_close(row):
    """
    الإغلاق السابق محسوب من تغير EGXBot: prev = price / (1 + pct/100).
    """
    price = row.get("السعر_EGXBot")
    pct = row.get("% التغير_EGXBot")

    if price is None or pct is None:
        return None
    if pd.isna(price) or pd.isna(pct) or price <= 0:
        return None

    denom = 1 + (float(pct) / 100.0)
    if denom <= 0:
        return None

    return round(float(price) / denom, 2)


# ============================================================
# مؤشر ATR ووقف الخسارة المقترح (جديد)
# ============================================================


# ============================================================
# سجل الأسعار اليومية (لحساب المؤشرات الحقيقية)
# ============================================================

_HISTORY: dict[str, dict] = {}

# الرموز اللي اتستبعدت لأنها مش أسهم. بنبلّغ عنها في التقرير وقت التغيير بس،
# عشان التقرير اليومي ميتحولش لسطر متكرر الناس تتعلم تتخطاه.
_EXCLUDED_SEEN: list[str] = []
_EXCLUDED_STATE = os.path.join(DATA_DIR, "excluded_state.json")
_EXCLUDED_CHANGE: dict = {"added": [], "removed": []}


def _record_exclusions(dropped):
    """يقارن المستبعد النهارده باللي كان مستبعد قبل كده، ويرجع اللي اتغير بس."""
    current = sorted({str(d) for d in dropped})
    try:
        with open(_EXCLUDED_STATE, encoding="utf-8") as fh:
            previous = sorted({str(d) for d in json.load(fh).get("excluded", [])})
    except Exception:
        previous = []

    added = [d for d in current if d not in previous]
    removed = [d for d in previous if d not in current]

    if current != previous:
        try:
            with open(_EXCLUDED_STATE, "w", encoding="utf-8") as fh:
                json.dump({"excluded": current}, fh, ensure_ascii=False, indent=2)
        except Exception as exc:
            print(f"⚠️ تعذر حفظ حالة الاستبعاد: {exc}")

    return {"added": added, "removed": removed}


def refresh_history(df):
    """يحدّث سجل الأسعار اليومية لكل سهم، ويرفض أي سلسلة سعرها مش مطابق لسعرنا."""
    ok = mismatch = failed = 0
    for _, row in df.iterrows():
        symbol = str(row.get("الرمز", "")).strip()
        if not symbol:
            continue
        price = row.get("السعر_المعتمد")
        trusted = float(price) if pd.notna(price) and price else None
        bars, status = price_history.refresh(symbol, trusted)
        if status == "ok":
            ok += 1
        elif status.startswith("rejected_mismatch"):
            mismatch += 1
            print(f"   ⚠️ {symbol}: {status}")
        else:
            failed += 1
            print(f"   ⚠️ {symbol}: {status}")
        if bars:
            # الصفوف اللي فيها إغلاق وأعلى وأدنى مع بعض، عشان السلاسل تفضل متطابقة الطول
            full = [b for b in bars if b.get("high") not in ("", None) and b.get("low") not in ("", None)]
            _HISTORY[symbol] = {
                "close": [float(b["close"]) for b in full],
                "high": [float(b["high"]) for b in full],
                "low": [float(b["low"]) for b in full],
                # تاريخ آخر شمعة فعلية في السجل — ده اللي بيقيس تأخر البيانات،
                # مش وقت سحبنا للسعر
                "last_bar": (full[-1].get("date", "")[:10] if full else None),
            }
    print(f"   📈 History: {ok} updated, {mismatch} rejected (wrong instrument), {failed} unavailable")
    return _HISTORY


# البورصة المصرية بتشتغل من الأحد للخميس، والإغلاق 14:30.
_TRADING_WEEKDAYS = (6, 0, 1, 2, 3)   # Sunday..Thursday (datetime.weekday: Mon=0)


def expected_last_session(now_cairo):
    """آخر جلسة تداول المفروض تكون خلصت، من غير أي مصدر خارجي.

    البورصة بتشتغل أحد-خميس والإغلاق 14:30. أي يوم قبل النهارده خلص، والنهارده
    خلص بس لو إحنا بعد 14:30. الأعياد مش معروفة هنا، فالتقرير بيقول التاريخ
    اللي المؤشرات محسوبة عليه بدل ما يصرخ: الجملة صحيحة في كل الحالات،
    والتحذير بيزيد بس لما الفرق يبقى جلسة أو أكتر.
    """
    today = now_cairo.date()
    after_close = (now_cairo.hour, now_cairo.minute) >= (14, 30)
    for back in range(10):
        day = today - timedelta(days=back)
        if day.weekday() not in _TRADING_WEEKDAYS:
            continue
        if back > 0 or after_close:
            return day.strftime("%Y-%m-%d")
    return None


def _closes(symbol):
    return (_HISTORY.get(str(symbol).strip()) or {}).get("close") or []


def calc_atr_and_stoploss(row):
    """
    ATR(14) من سجل الإغلاق الحقيقي، ووقف الخسارة = السعر - 1.5 * ATR.
    لو مفيش سجل كفاية، القيمة تفضل فاضية بدل ما نخترع نسبة.
    """
    try:
        price = row.get("السعر_المعتمد")
        symbol = str(row.get("الرمز", "")).strip()
        sup1 = row.get("الدعم الأول")

        if pd.isna(price) or price == 0:
            return pd.Series({"ATR": None, "وقف_الخسارة": None})

        hist = _HISTORY.get(symbol) or {}
        closes = hist.get("close") or []
        highs = hist.get("high") or []
        lows = hist.get("low") or []
        atr_value = indicators.atr(highs, lows, closes, 14) if len(closes) == len(highs) == len(lows) else None

        if atr_value is None:
            return pd.Series({"ATR": None, "وقف_الخسارة": None})

        atr_value = round(atr_value, 2)
        suggested_sl = price - (1.5 * atr_value)
        stop_loss = max(suggested_sl, sup1 * 0.99) if pd.notna(sup1) and sup1 and sup1 > 0 else suggested_sl

        # المسافة بين الوقف والدعم مكتوبة بالسنت، لأن الرقمين بيتحسبوا من
        # حاجتين مختلفتين (الوقف من ATR، والدعم من نطاق التداول) وبيتنشروا
        # جنب بعض. المسافة بتخلي العلاقة بينهم ظاهرة بدل ما القارئ يفترضها.
        if pd.notna(sup1) and sup1:
            gap = round(float(stop_loss) - float(sup1), 2)
            gap_pct = round((float(stop_loss) - float(sup1)) / float(price) * 100, 2)
        else:
            gap = None
            gap_pct = None

        return pd.Series({
            "ATR": atr_value,
            "وقف_الخسارة": round(stop_loss, 2),
            "المسافة_الوقف_عن_الدعم": gap,
            "% المسافة_الوقف_عن_الدعم": gap_pct,
        })
    except Exception:
        return pd.Series({"ATR": None, "وقف_الخسارة": None,
                          "المسافة_الوقف_عن_الدعم": None,
                          "% المسافة_الوقف_عن_الدعم": None})


# ============================================================
# الدعم والمقاومة
# ============================================================

def calc_support_resistance(row):
    try:
        price = row["السعر_المعتمد"]

        if pd.isna(price) or price == 0:
            return pd.Series({
                "الدعم الأول": None, "المقاومة الأولى": None,
                "مصدر_الدعم": "—", "مصدر_المقاومة": "—",
            })

        sup1 = row.get("أقرب_دعم_EGXBot")
        sup_source = "EGXBot"

        res1 = row.get("أقرب_مقاومة_EGXBot")
        res_source = "EGXBot"

        # لو المصدر الخارجي مش راجع مستوى، نستخدم نطاق التداول الفعلي من السجل.
        # مفيش نسبة ثابتة زي -5% أو +5%، ومفيش اختراع: لو مفيش سجل يبقى فاضي.
        if pd.isna(sup1) or pd.isna(res1):
            hist = _HISTORY.get(str(row.get("الرمز", "")).strip()) or {}
            s_lo, s_hi = indicators.swing_levels(
                hist.get("high") or [], hist.get("low") or [], float(price)
            )
            if pd.isna(sup1) and s_lo is not None:
                sup1 = s_lo
                sup_source = "نطاق التداول (20 جلسة)"
            if pd.isna(res1) and s_hi is not None:
                res1 = s_hi
                res_source = "نطاق التداول (20 جلسة)"

        if pd.isna(sup1):
            sup_source = "بيانات غير كافية"
        if pd.isna(res1):
            res_source = "بيانات غير كافية"

        return pd.Series({
            "الدعم الأول": sup1,
            "المقاومة الأولى": res1,
            "مصدر_الدعم": sup_source,
            "مصدر_المقاومة": res_source,
        })
    except:
        return pd.Series({
            "الدعم الأول": None, "المقاومة الأولى": None,
            "مصدر_الدعم": "خطأ", "مصدر_المقاومة": "خطأ",
        })


# ============================================================
# RSI (Relative Strength Index)
# ============================================================

def calc_rsi(row):
    """RSI الحقيقي (Wilder 14) من سجل الإغلاق. مفيش سجل = مفيش قيمة."""
    try:
        symbol = str(row.get("الرمز", "")).strip()
        closes = _closes(symbol)
        value = indicators.rsi_wilder(closes, 14)
        if value is None:
            return pd.Series({"RSI": None, "RSI_حالة": "❓ بيانات غير كافية", "RSI_لون": "⚪"})

        value = round(value, 1)
        if value >= 70:
            status, color = "🔴 تشبع شرائي", "🔴"
        elif value >= 60:
            status, color = "🟢 قوي", "🟢"
        elif value >= 40:
            status, color = "🟡 محايد", "🟡"
        elif value >= 30:
            status, color = "🟢 ضعيف", "🟢"
        else:
            status, color = "🟢 تشبع بيعي", "🟢"

        return pd.Series({"RSI": value, "RSI_حالة": status, "RSI_لون": color})
    except Exception:
        return pd.Series({"RSI": None, "RSI_حالة": "❓ بيانات غير كافية", "RSI_لون": "⚪"})


# ============================================================
# MACD
# ============================================================

def calc_macd(row):
    """MACD الحقيقي (12/26/9) من سجل الإغلاق."""
    try:
        symbol = str(row.get("الرمز", "")).strip()
        closes = _closes(symbol)
        result = indicators.macd(closes, 12, 26, 9)
        if result is None:
            return pd.Series({"MACD": None, "MACD_Signal": None, "MACD_Histogram": None,
                              "MACD_حالة": "❓ بيانات غير كافية"})

        macd_val, signal_val, histogram = result
        if macd_val > signal_val and histogram > 0:
            status = "🟢 تقاطع صاعد قوي" if histogram > abs(signal_val) * 0.1 else "🟢 صاعد"
        elif macd_val < signal_val and histogram < 0:
            status = "🔴 تقاطع هابط قوي" if histogram < -abs(signal_val) * 0.1 else "🔴 هابط"
        else:
            status = "⚪ محايد"

        return pd.Series({
            "MACD": round(macd_val, 4),
            "MACD_Signal": round(signal_val, 4),
            "MACD_Histogram": round(histogram, 4),
            "MACD_حالة": status,
        })
    except Exception:
        return pd.Series({"MACD": None, "MACD_Signal": None, "MACD_Histogram": None,
                          "MACD_حالة": "❓ بيانات غير كافية"})


# ============================================================
# المتوسطات الحركية + الاتجاه
# ============================================================

def calc_moving_averages(row):
    """متوسطات حقيقية من سجل الإغلاق، والاتجاه من ترتيبها."""
    try:
        symbol = str(row.get("الرمز", "")).strip()
        price = row.get("السعر_المعتمد")
        closes = _closes(symbol)

        if pd.isna(price) or price == 0 or len(closes) < 20:
            return pd.Series({
                "MA_20": None, "MA_50": None, "MA_200": None,
                "MA_20_diff": None, "MA_50_diff": None, "MA_200_diff": None,
                "الاتجاه": "❓ بيانات غير كافية",
            })

        trend, ma20, ma50, ma200 = indicators.trend_label(closes)

        def diff(ma):
            return round((price - ma) / ma * 100, 2) if ma else None

        return pd.Series({
            "MA_20": round(ma20, 3) if ma20 else None,
            "MA_50": round(ma50, 3) if ma50 else None,
            "MA_200": round(ma200, 3) if ma200 else None,
            "MA_20_diff": diff(ma20),
            "MA_50_diff": diff(ma50),
            "MA_200_diff": diff(ma200),
            "الاتجاه": trend,
        })
    except Exception:
        return pd.Series({
            "MA_20": None, "MA_50": None, "MA_200": None,
            "MA_20_diff": None, "MA_50_diff": None, "MA_200_diff": None,
            "الاتجاه": "❓ بيانات غير كافية",
        })


# ============================================================
# Stochastic
# ============================================================

def calc_stochastic(row):
    """Stochastic %K حقيقي (14 فترة) من سجل الأسعار."""
    try:
        symbol = str(row.get("الرمز", "")).strip()
        hist = _HISTORY.get(symbol) or {}
        closes = hist.get("close") or []
        highs = hist.get("high") or []
        lows = hist.get("low") or []

        if len(closes) < 14 or len(highs) < 14 or len(lows) < 14:
            return pd.Series({"Stochastic": None, "Stochastic_حالة": "❓ بيانات غير كافية"})

        hh = max(highs[-14:])
        ll = min(lows[-14:])
        if hh <= ll:
            return pd.Series({"Stochastic": None, "Stochastic_حالة": "❓ بيانات غير كافية"})

        stoch = (closes[-1] - ll) / (hh - ll) * 100
        status = "🔴 تشبع شرائي" if stoch >= 80 else ("🟢 تشبع بيعي" if stoch <= 20 else "🟡 محايد")
        return pd.Series({"Stochastic": round(stoch, 1), "Stochastic_حالة": status})
    except Exception:
        return pd.Series({"Stochastic": None, "Stochastic_حالة": "❓ بيانات غير كافية"})


# ============================================================
# Fibonacci
# ============================================================

def calc_fibonacci(row):
    try:
        high_52 = row.get("أعلى_52أسبوع")
        low_52 = row.get("أدنى_52أسبوع")

        if pd.isna(high_52) or pd.isna(low_52) or high_52 <= low_52:
            hist = _HISTORY.get(str(row.get("الرمز", "")).strip()) or {}
            high_52, low_52 = indicators.range_high_low(
                hist.get("high") or [], hist.get("low") or []
            )

        if high_52 is None or low_52 is None or pd.isna(high_52) or pd.isna(low_52) or high_52 <= low_52:
            return pd.Series({"Fib_236": None, "Fib_382": None, "Fib_500": None, "Fib_618": None, "Fib_786": None})

        diff = high_52 - low_52
        return pd.Series({
            "Fib_236": round(high_52 - diff * 0.236, 3),
            "Fib_382": round(high_52 - diff * 0.382, 3),
            "Fib_500": round(high_52 - diff * 0.500, 3),
            "Fib_618": round(high_52 - diff * 0.618, 3),
            "Fib_786": round(high_52 - diff * 0.786, 3),
        })
    except:
        return pd.Series({"Fib_236": None, "Fib_382": None, "Fib_500": None, "Fib_618": None, "Fib_786": None})


# ============================================================
# حالة التحديث
# ============================================================

def calc_last_bar(row):
    """تاريخ آخر شمعة في سجل السهم، عشان القارئ يعرف المؤشرات على أنهي إغلاق."""
    hist = _HISTORY.get(str(row.get("الرمز", "")).strip()) or {}
    return pd.Series({"تاريخ_آخر_شمعة": hist.get("last_bar")})


def calc_update_status(row, now_cairo):
    update_str = row.get("آخر_تحديث_EGXBot")
    if pd.isna(update_str) or not update_str:
        return pd.Series({"عمر_السعر_ساعات": None, "حالة_التحديث": "❓ غير معروف"})

    try:
        last_update = datetime.strptime(str(update_str).strip(), "%Y-%m-%d %H:%M").replace(tzinfo=CAIRO_TZ)
        hours_diff = (now_cairo - last_update).total_seconds() / 3600

        status = "🟢 حديث" if hours_diff < 6 else ("🟡 متوسط" if hours_diff < 24 else ("🟠 قديم" if hours_diff < 48 else "🔴 قديم جدًا"))
        return pd.Series({"عمر_السعر_ساعات": round(hours_diff, 1), "حالة_التحديث": status})
    except:
        return pd.Series({"عمر_السعر_ساعات": None, "حالة_التحديث": "❓ غير معروف"})


# ============================================================
# النسب والإشارات (مع فلتر السيولة للفرص الممتازة)
# ============================================================

def calc_metrics(row):
    try:
        price = row["السعر_المعتمد"]
        sup1 = row["الدعم الأول"]
        res1 = row["المقاومة الأولى"]
        # السيولة بالفلوس: قيمة التداول النهارده، ومتوسطها في آخر 10 جلسات.
        # فلتر عدد الأسهم كان معناه بيتغير 6000 مرة مع سعر السهم، فاتشال.
        today_value = row.get("قيمة_التداول")
        avg_volume = row.get("متوسط_الحجم_10")
        if pd.isna(today_value) and pd.notna(row.get("حجم_التداول")):
            today_value = row.get("حجم_التداول") * price if pd.notna(price) else None
        avg_value = avg_volume * price if pd.notna(avg_volume) and pd.notna(price) else None

        if avg_value is None:
            liquidity = "غير معروفة"
        elif avg_value >= MIN_AVG_TURNOVER_EGP:
            liquidity = "متاحة"
        else:
            liquidity = "ضعيفة"

        if pd.isna(price) or pd.isna(sup1) or pd.isna(res1) or price == 0:
            return pd.Series({"% للدعم 1": None, "% للمقاومة 1": None, "R/R": None,
                              "الإشارة": "بيانات ناقصة", "قيمة_التداول": today_value,
                              "متوسط_قيمة_التداول_10": avg_value, "السيولة": liquidity})

        pct_sup1 = ((price - sup1) / price) * 100
        pct_res1 = ((res1 - price) / price) * 100

        gain = res1 - price
        risk = price - sup1
        rr = gain / risk if risk > 0 else None
        # نسبة مكافأة/مخاطرة بمقام قريب من الصفر مش رقم، هي ضجيج: سهم المسافة
        # بينه وبين الدعم أقل من 1% بيطلع R/R 144 ويبان كأنه فرصة العمر.
        if rr is not None and risk < 0.01 * price:
            rr = None

        # القرب من الدعم حقيقة فنية، والسيولة حقيقة تانية. بنفصلهم بدل ما نخلطهم:
        # السهم القريب من الدعم وسيولته ضعيفة بيتقال عليه الاتنين في نفس السطر.
        tradeable = liquidity != "ضعيفة"
        if tradeable and pct_sup1 <= 1:
            signal = "🟢🟢 فرصة ممتازة"
        elif tradeable and pct_sup1 <= 3:
            signal = "🟢 قريب من الدعم"
        elif tradeable and pct_sup1 <= 5:
            signal = "🟡 متوسط"
        elif pct_sup1 <= 1:
            signal = "🟢🟢 قريب جداً من الدعم لكن سيولة ضعيفة"
        elif pct_sup1 <= 3:
            signal = "🟢 قريب من الدعم لكن سيولة ضعيفة"
        elif pct_sup1 <= 5:
            signal = "🟡 متوسط لكن سيولة ضعيفة"
        elif res1 > price and pct_res1 <= 2:
            signal = "🔴🔴 قريب جداً من المقاومة"
        elif res1 > price and pct_res1 <= 5:
            signal = "🟠 قريب من المقاومة"
        else:
            signal = "⚪ محايد"

        return pd.Series({
            "% للدعم 1": round(pct_sup1, 2),
            "% للمقاومة 1": round(pct_res1, 2),
            "R/R": round(rr, 2) if rr else None,
            "الإشارة": signal,
            "قيمة_التداول": today_value,
            "متوسط_قيمة_التداول_10": avg_value,
            "السيولة": liquidity,
        })
    except:
        return pd.Series({"% للدعم 1": None, "% للمقاومة 1": None, "R/R": None,
                          "الإشارة": "خطأ", "قيمة_التداول": None,
                          "متوسط_قيمة_التداول_10": None, "السيولة": "غير معروفة"})


# ============================================================
# الدمج الشامل
# ============================================================

def assert_unique_columns(df, where="process_all"):
    """يرفض أي إطار فيه عمود متكرر.

    اختيار أعمدة بقائمة فيها اسم متكرر بيضاعف العمود بصمت: الشيت يبان سليم
    وفيه نفس العمود أربع مرات. الفحص ده بيتشغل في كل تشغيل، مش في الاختبارات بس.
    """
    dupes = [c for c in df.columns[df.columns.duplicated()].tolist()]
    if dupes:
        raise ValueError(
            f"أعمدة مكررة بعد {where}: {sorted(set(dupes))} — "
            "ده بيعني اختيار أعمدة بقائمة فيها اسم مكرر"
        )
    return df


def process_all(df_result, df_egxbot):
    # استبعاد الصفوف اللي مش أسهم (زي FCMD)، بشرط يكون الاستبعاد ظاهر مش صامت
    try:
        from config import EXCLUDED_SYMBOLS
    except Exception:
        EXCLUDED_SYMBOLS = set()
    if EXCLUDED_SYMBOLS:
        dropped = df_result[df_result["الرمز"].astype(str).isin(EXCLUDED_SYMBOLS)]["الرمز"].tolist()
        _EXCLUDED_SEEN.clear()
        _EXCLUDED_SEEN.extend(dropped)
        _EXCLUDED_CHANGE.clear()
        _EXCLUDED_CHANGE.update(_record_exclusions(dropped))
        if dropped:
            print(f"🚫 Excluded (not a real stock): {', '.join(dropped)}")
            df_result = df_result[~df_result["الرمز"].astype(str).isin(EXCLUDED_SYMBOLS)]
            df_egxbot = df_egxbot[~df_egxbot["الرمز"].astype(str).isin(EXCLUDED_SYMBOLS)]

    df = df_result.merge(
        df_egxbot.drop(columns=["error"], errors="ignore"),
        on="الرمز", how="left", suffixes=("", "_e")
    )
    df = df.loc[:, ~df.columns.duplicated()]

    # 0.0) تصحيح الأسماء: سحب الاسم من الصفحة بيلتقط أحياناً اسم مؤشر
    #      (زي "مؤشر الشريعة EGX33") بدل اسم السهم. اسم TradingView الرسمي هو المرجع.
    if "الاسم_الرسمي" in df.columns:
        names = df["اسم السهم"].astype(str)
        broken = names.str.contains("مؤشر", na=False) | names.eq("غير معروف") | names.eq("nan")
        fixable = broken & df["الاسم_الرسمي"].notna()
        df.loc[fixable, "اسم السهم"] = df.loc[fixable, "الاسم_الرسمي"]

    # 0) الإغلاق السابق من تغير EGXBot
    df["إغلاق_سابق"] = df.apply(derive_prev_close, axis=1)

    # 1) السعر المعتمد
    price_series = df.apply(pick_price, axis=1)
    df = pd.concat([df, price_series], axis=1)

    # 1.5) سجل الأسعار اليومية (المؤشرات بتتحسب منه)
    print("   📈 Refreshing daily price history...")
    refresh_history(df)

    # 2) الدعم والمقاومة
    sr_series = df.apply(calc_support_resistance, axis=1)
    df = pd.concat([df, sr_series], axis=1)

    # 3) ATR ووقف الخسارة (جديد)
    print("   📊 Computing ATR & Stop Loss...")
    atr_series = df.apply(calc_atr_and_stoploss, axis=1)
    df = pd.concat([df, atr_series], axis=1)

    # 4) المؤشرات الفنية
    print("   📊 Computing RSI...")
    rsi_series = df.apply(calc_rsi, axis=1)
    df = pd.concat([df, rsi_series], axis=1)

    print("   📊 Computing MACD...")
    macd_series = df.apply(calc_macd, axis=1)
    df = pd.concat([df, macd_series], axis=1)

    print("   📊 Computing MAs...")
    ma_series = df.apply(calc_moving_averages, axis=1)
    df = pd.concat([df, ma_series], axis=1)

    print("   📊 Computing Stochastic...")
    stoch_series = df.apply(calc_stochastic, axis=1)
    df = pd.concat([df, stoch_series], axis=1)

    print("   📊 Computing Fibonacci...")
    fib_series = df.apply(calc_fibonacci, axis=1)
    df = pd.concat([df, fib_series], axis=1)

    # 5) النسب والإشارات
    df = df.drop(columns=["% للدعم 1", "% للمقاومة 1", "R/R", "الإشارة"], errors="ignore")
    # الأعمدة اللي بترجع من calc_metrics موجودة أصلاً في df (زي قيمة_التداول
    # الجاية من TradingView)، فبنشيل المكرر قبل الاختيار بالأسماء: الاختيار
    # بقائمة فيها اسم مكرر بيضاعف العمود نفسه.
    df = df.loc[:, ~df.columns.duplicated()]
    metrics = df.apply(calc_metrics, axis=1)
    df = pd.concat([df, metrics], axis=1)
    df = df.loc[:, ~df.columns.duplicated()]

    # 6) حالة التحديث
    now_cairo = datetime.now(CAIRO_TZ)
    df["تاريخ_السحب"] = now_cairo.strftime("%Y-%m-%d %H:%M")
    update_status = df.apply(lambda r: calc_update_status(r, now_cairo), axis=1)
    df = pd.concat([df, update_status], axis=1)

    # تاريخ آخر شمعة لكل سهم، والجلسة اللي المفروض تكون خلصت
    last_bar = df.apply(calc_last_bar, axis=1)
    df = pd.concat([df, last_bar], axis=1)
    df["الجلسة_المتوقعة"] = expected_last_session(now_cairo)

    # 7) ترتيب الأعمدة
    final_cols = [
        "الرمز", "اسم السهم", "التصنيف",
        "عدد المصادر الخضراء", "المصادر المتفقة",
        "السعر_المعتمد", "مستوى_الثقة", "المصدر_المعتمد",
        "السعر_EGXBot",
        "آخر_تحديث_EGXBot", "تاريخ_السحب",
        "عمر_السعر_ساعات", "حالة_التحديث",
        "% التغير_EGXBot", "التقييم_الفني",
        "الافتتاح", "الأعلى", "الأدنى", "إغلاق_سابق",
        "حجم_التداول", "القيمة_السوقية",
        "مكرر_الربحية", "ربحية_السهم", "عائد_التوزيع",
        "أعلى_52أسبوع", "أدنى_52أسبوع",
        "المقاومة الأولى", "الدعم الأول",
        "ATR", "وقف_الخسارة",
        "المسافة_الوقف_عن_الدعم", "% المسافة_الوقف_عن_الدعم",
        "مصدر_الدعم", "مصدر_المقاومة",
        "% للدعم 1", "% للمقاومة 1", "R/R",
        "قيمة_التداول", "متوسط_قيمة_التداول_10", "السيولة",
        "أقرب_دعم_EGXBot", "أقرب_مقاومة_EGXBot",
        "MA_20", "MA_50", "MA_200",
        "MA_20_diff", "MA_50_diff", "MA_200_diff",
        "الاتجاه",
        "تاريخ_آخر_شمعة", "الجلسة_المتوقعة",
        "RSI", "RSI_حالة", "RSI_لون",
        "MACD", "MACD_Signal", "MACD_Histogram", "MACD_حالة",
        "Stochastic", "Stochastic_حالة",
        "Fib_236", "Fib_382", "Fib_500", "Fib_618", "Fib_786",
        "الإشارة"
    ]
    assert_unique_columns(df, "خطوة ترتيب الأعمدة")
    final_cols = [c for c in final_cols if c in df.columns]
    extra = [c for c in df.columns if c not in final_cols]
    df = df[final_cols + extra]

    assert_unique_columns(df, "process_all")
    return df


# ============================================================
# ملخص إحصائي
# ============================================================

def _biggest_stop_gap(df):
    """أكبر فرق بين الوقف والدعم، للسطر اللي بيشرح إن الرقمين أساسهم مختلف."""
    if "المسافة_الوقف_عن_الدعم" not in df.columns or not df["المسافة_الوقف_عن_الدعم"].notna().any():
        return {}
    row = df.loc[df["المسافة_الوقف_عن_الدعم"].idxmax()]
    return {
        "symbol": str(row.get("الرمز", "")),
        "stop": float(row.get("وقف_الخسارة")),
        "support": float(row.get("الدعم الأول")),
        "gap": float(row.get("المسافة_الوقف_عن_الدعم")),
    }


def get_stats(df):
    return {
        "total": len(df),
        "pure": len(df[df["عدد المصادر الخضراء"] == 6]),
        "strong": len(df[df["عدد المصادر الخضراء"] == 5]),
        "good": len(df[df["عدد المصادر الخضراء"] == 4]),
        "ok": len(df[df["عدد المصادر الخضراء"] == 3]),
        "excellent": len(df[df["الإشارة"] == "🟢🟢 فرصة ممتازة"]),
        "near_support": len(df[df["الإشارة"].isin(["🟢🟢 فرصة ممتازة", "🟢 قريب من الدعم"])]),
        "weak_liquidity": len(df[df["الإشارة"].astype(str).str.contains("سيولة ضعيفة", na=False)]),
        "warning": len(df[df["الإشارة"].str.contains("مقاومة", na=False)]),
        "avg_rr": round(df["R/R"].mean(), 2) if df["R/R"].notna().any() else 0,
        "sectors": df["التصنيف"].nunique(),
        "rsi_overbought": len(df[df["RSI"] >= 70]) if "RSI" in df.columns else 0,
        "rsi_oversold": len(df[df["RSI"] <= 30]) if "RSI" in df.columns else 0,
        "macd_bullish": len(df[df["MACD_حالة"].str.contains("صاعد", na=False)]) if "MACD_حالة" in df.columns else 0,
        "macd_bearish": len(df[df["MACD_حالة"].str.contains("هابط", na=False)]) if "MACD_حالة" in df.columns else 0,
        "uptrend": len(df[df["الاتجاه"].str.contains("صاعد", na=False)]) if "الاتجاه" in df.columns else 0,
        "downtrend": len(df[df["الاتجاه"].str.contains("هابط", na=False)]) if "الاتجاه" in df.columns else 0,
        # تغطية المؤشرات: كام سهم عنده سجل أسعار حقيقي، وكام واحد فاضي بالقصد
        "tech_covered": int(df["RSI"].notna().sum()) if "RSI" in df.columns else 0,
        "tech_missing": (
            df.loc[df["RSI"].isna(), "الرمز"].astype(str).tolist()
            if "RSI" in df.columns else []
        ),
        "levels_ok": int(df["الدعم الأول"].notna().sum()) if "الدعم الأول" in df.columns else 0,
        "last_bar_date": (
            str(df["تاريخ_آخر_شمعة"].dropna().max()) if "تاريخ_آخر_شمعة" in df.columns
            and df["تاريخ_آخر_شمعة"].notna().any() else None
        ),
        "expected_session": (
            str(df["الجلسة_المتوقعة"].iloc[0]) if "الجلسة_المتوقعة" in df.columns
            and df["الجلسة_المتوقعة"].notna().any() else None
        ),
        "lagging_names": (
            int((df["تاريخ_آخر_شمعة"] < df["الجلسة_المتوقعة"]).sum())
            if "تاريخ_آخر_شمعة" in df.columns and "الجلسة_المتوقعة" in df.columns else 0
        ),
        "stop_above_support": (
            int((df["المسافة_الوقف_عن_الدعم"] > 0).sum())
            if "المسافة_الوقف_عن_الدعم" in df.columns else 0
        ),
        "stop_gap_max": _biggest_stop_gap(df),
        "rr_count": int(df["R/R"].notna().sum()) if "R/R" in df.columns else 0,
        "excluded": list(_EXCLUDED_SEEN),
        "excluded_change": dict(_EXCLUDED_CHANGE),
    }
