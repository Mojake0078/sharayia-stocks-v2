"""
Sharayia Stocks - Telegram Utilities
أدوات التعامل مع بوت تلجرام
"""

import os
import time
import requests
from datetime import datetime
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, CAIRO_TZ


# أكواد تليجرام دي معناها رفض نهائي: التوكن غلط، أو الشات غلط، أو البوت متوقف.
# مش هنعدي عليها بالسكات، لأن معناها إن التقرير مجاش خلاص.
REJECT_CODES = {400, 401, 403, 404}


class TelegramRejected(Exception):
    """تليجرام رفض الطلب بشكل نهائي."""


def token_shape():
    """وصف شكل التوكن من غير أي جزء من قيمته."""
    if not TELEGRAM_TOKEN:
        return "empty"
    return (f"len={len(TELEGRAM_TOKEN)} "
            f"first={'digit' if TELEGRAM_TOKEN[0].isdigit() else 'not-digit'} "
            f"has_colon={':' in TELEGRAM_TOKEN}")


_preflight_result = None


def preflight():
    """يسأل تليجرام «أنا مين» قبل أي إرسال، مرة واحدة في كل تشغيل.

    اللي بيطبع: ok والوصف وشكل التوكن. مفيش أي جزء من التوكن في اللوج.
    """
    global _preflight_result
    if _preflight_result is not None:
        return _preflight_result
    if not TELEGRAM_TOKEN:
        print(f"[telegram] getMe skipped shape={token_shape()}", flush=True)
        _preflight_result = False
        return False
    try:
        r = requests.get(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getMe", timeout=15)
        try:
            j = r.json()
        except Exception:
            j = {}
        ok = bool(j.get("ok"))
        desc = j.get("description", "")
        print(f"[telegram] getMe ok={ok} status={r.status_code} "
              f"description={desc!r} shape={token_shape()}", flush=True)
        _preflight_result = ok
        return ok
    except Exception as e:
        print(f"[telegram] getMe exception={e.__class__.__name__} shape={token_shape()}", flush=True)
        _preflight_result = False
        return False


def _describe(r):
    try:
        j = r.json()
        return j.get("description") or r.text[:300]
    except Exception:
        return r.text[:300]


def _check(r):
    """True لو تليجرام قبل الطلب. بترمي TelegramRejected على الرفض النهائي. False للمشاكل المؤقتة."""
    if 200 <= r.status_code < 300:
        return True
    desc = _describe(r)
    if r.status_code in REJECT_CODES:
        raise TelegramRejected(f"HTTP {r.status_code}: {desc}")
    print(f"⚠️ Telegram transient error {r.status_code}: {desc}", flush=True)
    return False


def send_message(text, parse_mode="Markdown", disable_preview=False):
    preflight()
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        raise TelegramRejected("TELEGRAM_BOT_TOKEN أو TELEGRAM_CHAT_ID مش متظبطين")

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text[:4096],
        "parse_mode": parse_mode,
        "disable_web_page_preview": disable_preview,
    }
    for attempt in (1, 2):
        try:
            r = requests.post(url, data=payload, timeout=15)
        except Exception as e:
            print(f"⚠️ Telegram network error (محاولة {attempt}): {e}", flush=True)
            time.sleep(3)
            continue
        if _check(r):
            return True
        time.sleep(3)
    return False


def send_document(file_path, caption=""):
    preflight()
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        raise TelegramRejected("TELEGRAM_BOT_TOKEN أو TELEGRAM_CHAT_ID مش متظبطين")

    if not os.path.exists(file_path):
        raise TelegramRejected(f"ملف التقرير مش موجود: {file_path}")

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendDocument"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "caption": caption[:1024],
        "parse_mode": "Markdown",
    }
    for attempt in (1, 2):
        try:
            with open(file_path, "rb") as f:
                r = requests.post(url, files={"document": f}, data=data, timeout=60)
        except Exception as e:
            print(f"⚠️ Send document network error (محاولة {attempt}): {e}", flush=True)
            time.sleep(3)
            continue
        if _check(r):
            print(f"   📎 Sent: {os.path.basename(file_path)}")
            return True
        time.sleep(3)
    return False


# الجملة اللي بتوصف المؤشرات: وصف مش توقع. لو بقت مش صحيحة لأي رقم في القسم، القسم يتشال.
_DESCRIPTIVE = ("المؤشرات دي بتوصف مكان السهم بالنسبة لنطاقه وأسعاره المتوسطة، مش بتتوقع اتجاهه")


def _excluded_line(stats):
    """الرمز اللي اتستبعد لأنه مش سهم: بنقوله وقت ما يتغير بس.

    سطر متكرر كل يوم بيتحول لضجيج الناس تتعلم تتخطاه، فاليوم اللي يهم فيه
    مش هيتقري. التغيير بس هو اللي بيظهر في التقرير، والباقي في اللوج.
    """
    change = stats.get("excluded_change") or {}
    added = change.get("added") or []
    removed = change.get("removed") or []
    if not added and not removed:
        return ""
    parts = []
    if added:
        parts.append(
            f"🚫 استُبعد {' ، '.join(str(d) for d in added)} من القائمة: مش سهم حقيقي "
            "(مفيش له سعر ولا حجم تداول)."
        )
    if removed:
        parts.append(f"↩️ رجع {' ، '.join(str(d) for d in removed)} للقائمة.")
    return "\n".join(parts) + "\n"


def _close_date_line(stats):
    """المؤشرات على أنهي إغلاق بالظبط، ولو في جلسة ناقصة تتقال مش تتسكت."""
    last = stats.get("last_bar_date")
    expected = stats.get("expected_session")
    if not last:
        return ""
    line = f"📅 محسوبة على إغلاق *{last}*"
    if expected and last < expected:
        line += f" — وجلسة *{expected}* مش في السجل"
    return line + "\n"


def _stop_gap_line(stats):
    """الوقف والدعم أساسهم مختلف، فالمسافة بينهم بتتكتب بدل ما القارئ يفترضها."""
    gap = stats.get("stop_gap_max") or {}
    above = stats.get("stop_above_support") or 0
    if not gap:
        return ""
    return (
        f"⚖️ الوقف محسوب على أساس ATR، والدعم على أساس نطاق التداول: "
        f"الوقف فوق الدعم في *{above}* سهم. أقصاهم {gap.get('symbol')}: "
        f"وقف {float(gap.get('stop')):.2f} ودعم {float(gap.get('support')):.2f}، "
        f"فرق {float(gap.get('gap')):.2f} جنيه.\n"
    )


def _missing_line(stats):
    """سطر واضح عن الأسهم اللي مالهاش سجل أسعار، عشان محدش يفتكر التطبيق بايظ."""
    missing = stats.get("tech_missing") or []
    if not missing:
        return ""
    names = " ، ".join(str(m) for m in missing)
    return (
        f"⚪️ *{len(missing)}* أسهم بدون سجل أسعار تاريخي، فأعمدتهم الفنية فاضية بالقصد: {names}\n"
        "   (المصدر مش بيوفر تاريخ ليهم، مش خطأ في التطبيق)\n"
    )


def send_daily_report(stats):
    today = datetime.now(CAIRO_TZ).strftime("%Y-%m-%d (%A)")
    text = f"""📊 *تقرير Sharayia Stocks*
📅 {today}

━━━━━━━━━━━━━━━━━━━━
🎯 إجمالي الأسهم: *{stats.get('total', 0)}*
✨ نقية (6/6): *{stats.get('pure', 0)}*
🥈 قوية جدًا (5/6): {stats.get('strong', 0)}
🥉 قوية (4/6): {stats.get('good', 0)}
✅ مقبولة (3/6): {stats.get('ok', 0)}

🟢🟢 فرص ممتازة: *{stats.get('excellent', 0)}*
🟢 قريب من الدعم: *{stats.get('near_support', 0)}*
🟡 قريب من الدعم لكن سيولة ضعيفة: {stats.get('weak_liquidity', 0)}
🔴 تحذير مقاومة: {stats.get('warning', 0)}

━━━━━━━━━━━━━━━━━━━━
🏭 القطاعات: {stats.get('sectors', 0)}
{_stop_gap_line(stats)}
━━━━━━━━━━━━━━━━━━━━
📐 *المؤشرات الفنية:* محسوبة من سجل أسعار يومي حقيقي لـ *{stats.get('tech_covered', 0)}* من *{stats.get('total', 0)}* سهم
{_close_date_line(stats)}
_{_DESCRIPTIVE}_
{_missing_line(stats)}{_excluded_line(stats)}
"""
    return send_message(text)


def send_error_report(error_msg):
    now = datetime.now(CAIRO_TZ).strftime('%Y-%m-%d %H:%M')
    text = f"""❌ *خطأ في Sharayia Stocks*

🕐 {now} (القاهرة)

🔴 *الخطأ:*
`{str(error_msg)[:500]}`
"""
    return send_message(text)


def send_startup_message():
    now = datetime.now(CAIRO_TZ).strftime('%Y-%m-%d %H:%M')
    text = f"""🚀 *Sharayia Stocks بدأ التشغيل*

🕐 {now} (القاهرة)
⏳ في انتظار النتائج...
"""
    return send_message(text)


def send_price_warning(lagging_count, total, oldest_hours=None, last_bar=None, expected=None):
    """تحذير تأخر البيانات: بيتقاس بتاريخ آخر شمعة، مش بوقت سحبنا للسعر."""
    now = datetime.now(CAIRO_TZ).strftime('%Y-%m-%d %H:%M')
    if last_bar and expected:
        text = f"""⚠️ *تحذير: المؤشرات على إغلاق قديم*

🕐 {now} (القاهرة)

📅 آخر شمعة في السجل: *{last_bar}*
📅 آخر جلسة تداول: *{expected}*
🔴 *{lagging_count}* من *{total}* سهم عندهم سجل: الجلسة الأخيرة ناقصة

🔄 التقرير شغال، بس المؤشرات محسوبة على الإغلاق اللي قبله
"""
    else:
        text = f"""⚠️ *تحذير: أسعار قديمة*

🕐 {now} (القاهرة)

🔴 *{lagging_count}* من *{total}* سهم عندهم أسعار قديمة
"""
    return send_message(text)