"""
Sharayia Stocks - Repo Storage
تخزين التقارير داخل الريبو بدل Google Drive

كل مخرجات التشغيل بتتكتب في مجلدات الريبو (reports/ و data/) والـ workflow
هو اللي بيعمل commit ليها ويرفعها artifact على GitHub، فمفيش أي اعتماد
على Google Drive أو OAuth.
"""

import json
import os
from datetime import datetime

from config import REPORTS_DIR, CAIRO_TZ


def _stamp(when=None):
    return (when or datetime.now(CAIRO_TZ)).strftime("%Y-%m-%d")


def report_path(when=None):
    """مسار تقرير اليوم: reports/stocks_analysis_YYYY-MM-DD.xlsx"""
    return os.path.join(REPORTS_DIR, f"stocks_analysis_{_stamp(when)}.xlsx")


def summary_path(when=None):
    """مسار ملخص اليوم: reports/summary_YYYY-MM-DD.json"""
    return os.path.join(REPORTS_DIR, f"summary_{_stamp(when)}.json")


def write_summary(stats, total, path, extra=None):
    """يكتب ملخص التشغيل كـ JSON عشان يبان في الريبو من غير ما تفتح الإكسل."""
    payload = {
        "date": _stamp(),
        "generated_at": datetime.now(CAIRO_TZ).strftime("%Y-%m-%d %H:%M"),
        "total_stocks": total,
        "stats": stats,
    }
    if extra:
        payload.update(extra)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    return path
