"""
Sharayia Stocks - Configuration
الإعدادات الرئيسية للمشروع
"""

import os
from zoneinfo import ZoneInfo

# المنطقة الزمنية
CAIRO_TZ = ZoneInfo("Africa/Cairo")

# ============================================================
# المسارات الأساسية
# ============================================================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, "data")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
HISTORY_DIR = os.path.join(BASE_DIR, "history")
CHARTS_DIR = os.path.join(BASE_DIR, "charts")
DOCS_DIR = os.path.join(BASE_DIR, "docs")

# إنشاء المجلدات لو مش موجودة
for _d in [DATA_DIR, REPORTS_DIR, HISTORY_DIR, CHARTS_DIR, DOCS_DIR]:
    os.makedirs(_d, exist_ok=True)

# ============================================================
# الملفات
# ============================================================
# Data (ملفات البيانات)
DF_RESULT_FILE = os.path.join(DATA_DIR, "df_result.csv")
DF_PRICES_FILE = os.path.join(DATA_DIR, "df_prices.csv")
DF_EGXBOT_FILE = os.path.join(DATA_DIR, "df_egxbot.csv")
DF_FINAL_FILE = os.path.join(DATA_DIR, "df_final_complete.csv")
LAST_FETCH_FILE = os.path.join(DATA_DIR, "last_stock_fetch.txt")

# Reports (التقارير)
EXCEL_FILE = os.path.join(REPORTS_DIR, "stocks_analysis_final.xlsx")
GREEN_STOCKS_FILE = os.path.join(REPORTS_DIR, "green_stocks.xlsx")

# History (السجل التاريخي)
HISTORY_FILE = os.path.join(HISTORY_DIR, "stock_history.xlsx")

# Charts (الرسوم البيانية)
CHART_FILE = os.path.join(CHARTS_DIR, "dashboard_charts.png")

# ============================================================
# المصادر الشرعية
# ============================================================
SOURCES = [
    "مصفّى", "مصفي",
    "كاشف",
    "بنك فيصل",
    "أسطول",
    "Islamicly / Thndr",
    "جروب الأسهم الشرعية فقط",
]

MIN_GREEN = 3

# رموز بتظهر في السحب ومش أسهم حقيقية: FCMD صف وهمي اسمه "مؤشر الشريعة EGX33"،
# مفيش له سعر ولا حجم تداول ولا وجود على TradingView. بنستبعده وبنقول ده في التقرير.
EXCLUDED_SYMBOLS = {"FCMD"}

# حد السيولة: السهم يعتبر قابل للتداول لو متوسط قيمة التداول اليومية في آخر
# 10 جلسات 2,000,000 جنيه على الأقل. الرقم ده هو العشير الأدنى في البورصة
# (9 من 81 سهم النهارده)، ومعناه إن أمر بـ100 ألف جنيه يبقى 5% من يوم تداول
# عادي للسهم، وأي أمر أصغر يبقى 2% أو أقل. الرقم قابل للتغيير من هنا وبس.
MIN_AVG_TURNOVER_EGP = 2_000_000

# ============================================================
# الروابط
# ============================================================
STOCKS_URL = "https://stocks.templatesnippet.com/stocks"
MUBASHER_URL = "https://www.mubasher.info/markets/EGX/stocks/{}"
EGXBOT_URL = "https://egxbot.com/stock/{}"

# ============================================================
# Telegram
# ============================================================
def _clean_secret(raw):
    """ينضّف *شكل* السر، مش قيمته: مسافة اللصق، علامات التنصيص، وكلمة bot في الأول.

    تليجرام بيرجّع 404 Not Found لما شكل التوكن غلط، و401 Unauthorized لما يكون
    شكله صح ومش صالح. الاتنين فشل، بس الأول بيتبعت لطلب توكن جديد وهو مش محتاج.
    """
    v = (raw or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        v = v[1:-1].strip()
    if v[:3].lower() == "bot":
        v = v[3:].strip()
    return v


TELEGRAM_TOKEN = _clean_secret(os.getenv("TELEGRAM_BOT_TOKEN"))
TELEGRAM_CHAT_ID = _clean_secret(os.getenv("TELEGRAM_CHAT_ID"))

# ============================================================
# التخزين: الريبو نفسه (مفيش Google Drive خلاص)
# ============================================================

# ============================================================
# الإعدادات العامة
# ============================================================
FETCH_INTERVAL_DAYS = 30
REQUEST_DELAY = 2.5
MAX_TIMEOUT = 30000