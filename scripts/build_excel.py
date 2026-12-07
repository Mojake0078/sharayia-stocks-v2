"""
Sharayia Stocks - Excel Builder (Enhanced Pro - Safe Edition)
بناء ملف Excel الشامل — النسخة الاحترافية الآمنة
═════════════════════════════════════════════════════════════
"""

import os
import pandas as pd
from datetime import datetime
import matplotlib
matplotlib.rcParams['font.family'] = 'DejaVu Sans'
matplotlib.rcParams['axes.unicode_minus'] = False
import matplotlib.pyplot as plt

from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import (
    ColorScaleRule, FormulaRule, CellIsRule, DataBarRule
)
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

from config import EXCEL_FILE, CHART_FILE, HISTORY_FILE, CAIRO_TZ


# ============================================================
# 1) السجل التاريخي التراكمي
# ============================================================

def append_daily_history(df_current):
    """تُرجِع (df_combined, df_previous_day)."""
    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    today_str = datetime.now(CAIRO_TZ).strftime('%Y-%m-%d')

    cols_to_keep = ['الرمز', 'اسم السهم', 'السعر_المعتمد',
                    'حجم_التداول', 'RSI', 'ATR', 'الاتجاه']
    existing_cols = [c for c in cols_to_keep if c in df_current.columns]

    df_to_save = df_current[existing_cols].copy()
    df_to_save['تاريخ_التسجيل'] = today_str

    df_previous_day = pd.DataFrame()

    if os.path.exists(HISTORY_FILE):
        try:
            df_old = pd.read_excel(HISTORY_FILE)
            if 'تاريخ_التسجيل' in df_old.columns:
                past = df_old[df_old['تاريخ_التسجيل'] != today_str].copy()
                if not past.empty:
                    last_date = past['تاريخ_التسجيل'].max()
                    df_previous_day = past[past['تاريخ_التسجيل'] == last_date].copy()
                df_combined = pd.concat([past, df_to_save], ignore_index=True)
            else:
                df_combined = df_to_save
        except Exception:
            df_combined = df_to_save
    else:
        df_combined = df_to_save

    df_combined.to_excel(HISTORY_FILE, index=False)
    print(f"✅ [History] Updated cumulative history for {today_str}")
    return df_combined, df_previous_day


# ============================================================
# 2) الرسوم البيانية
# ============================================================

def create_charts(df, output_path):
    try:
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))

        # (1) توزيع المصادر
        ax1 = axes[0, 0]
        if "عدد المصادر الخضراء" in df.columns:
            tier_counts = df["عدد المصادر الخضراء"].value_counts().sort_index(ascending=False)
            colors_tier = ["#D0F0F0", "#D9E1F2", "#E2EFDA", "#FFF2CC"]
            bars = ax1.bar([f"{i} مصادر" for i in tier_counts.index],
                           tier_counts.values,
                           color=colors_tier[:len(tier_counts)], edgecolor="black")
            for b, v in zip(bars, tier_counts.values):
                ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3,
                         str(v), ha='center', fontsize=11, fontweight="bold")
        ax1.set_title("توزيع الأسهم حسب عدد المصادر", fontsize=13, fontweight="bold")
        ax1.set_ylabel("عدد الأسهم")
        ax1.grid(axis="y", alpha=0.3)

        # (2) توزيع الإشارات
        ax2 = axes[0, 1]
        signal_map = {
            "🟢🟢 فرصة ممتازة": "فرصة ممتازة",
            "🟢 قريب من الدعم": "قريب من الدعم",
            "🟡 متوسط": "متوسط",
            "🟠 قريب من المقاومة": "قريب من المقاومة",
            "🔴🔴 قريب جداً من المقاومة": "تحذير مقاومة",
            "⚪ محايد": "محايد",
        }
        if "الإشارة" in df.columns:
            signal_counts = df["الإشارة"].value_counts()
            signal_labels = [signal_map.get(s, s) for s in signal_counts.index]
            colors_signal = {
                "فرصة ممتازة": "#00B050", "قريب من الدعم": "#92D050",
                "متوسط": "#FFEB9C", "قريب من المقاومة": "#FFC000",
                "تحذير مقاومة": "#FF0000", "محايد": "#A6A6A6"
            }
            sig_colors = [colors_signal.get(s, "#888888") for s in signal_labels]
            ax2.pie(signal_counts.values, labels=signal_labels, autopct='%1.0f%%',
                    colors=sig_colors, startangle=90,
                    wedgeprops={"edgecolor": "black"}, textprops={'fontsize': 9})
        ax2.set_title("توزيع الإشارات", fontsize=13, fontweight="bold")

        # (3) أعلى 10 قطاعات
        ax3 = axes[1, 0]
        if "التصنيف" in df.columns:
            sector_counts = df["التصنيف"].value_counts().head(10)
            ax3.barh(sector_counts.index[::-1], sector_counts.values[::-1],
                     color="#4A90E2", edgecolor="black")
            for i, v in enumerate(sector_counts.values[::-1]):
                ax3.text(v + 0.2, i, str(v), va='center',
                         fontsize=10, fontweight="bold")
        ax3.set_title("أعلى 10 قطاعات", fontsize=13, fontweight="bold")
        ax3.set_xlabel("عدد الأسهم")
        ax3.grid(axis="x", alpha=0.3)

        # (4) توزيع الثقة
        ax4 = axes[1, 1]
        trust_map = {"🟢🟢 ممتازة": "ممتازة", "🟢 عالية": "عالية",
                     "🟡 متوسطة": "متوسطة", "🟠 منخفضة": "منخفضة"}
        if "مستوى_الثقة" in df.columns:
            trust_counts = df["مستوى_الثقة"].value_counts()
            trust_labels = [trust_map.get(s, s) for s in trust_counts.index]
            trust_colors_map = {"ممتازة": "#00B050", "عالية": "#92D050",
                                "متوسطة": "#FFEB9C", "منخفضة": "#FFC000"}
            t_colors = [trust_colors_map.get(s, "#888888") for s in trust_labels]
            ax4.bar(trust_labels, trust_counts.values, color=t_colors,
                    edgecolor="black")
            for i, v in enumerate(trust_counts.values):
                ax4.text(i, v + 0.3, str(v), ha='center',
                         fontsize=11, fontweight="bold")
        ax4.set_title("توزيع مستوى الثقة", fontsize=13, fontweight="bold")
        ax4.set_ylabel("عدد الأسهم")
        ax4.grid(axis="y", alpha=0.3)

        plt.tight_layout()
        plt.savefig(output_path, dpi=100, bbox_inches='tight')
        plt.close()
    except Exception as e:
        print(f"⚠️  [Charts] Failed: {e}")
    return output_path


# ============================================================
# 3) بناء أوراق القطاع والفئة
# ============================================================

def build_sector_sheet(df, all_cols):
    rows = []
    if "التصنيف" not in df.columns:
        return pd.DataFrame(rows, columns=all_cols)

    sectors = df["التصنيف"].dropna().unique()
    for sec in sorted(sectors):
        sec_df = df[df["التصنيف"] == sec]
        rows.append({col: f"═══ {sec} ({len(sec_df)} سهم) ═══" if col == "الرمز" else ""
                     for col in all_cols})
        for _, r in sec_df.iterrows():
            rows.append(r.to_dict())

        avg_green = (sec_df["عدد المصادر الخضراء"].mean()
                     if "عدد المصادر الخضراء" in sec_df.columns else 0)
        pure_count = (len(sec_df[sec_df["عدد المصادر الخضراء"] == 6])
                      if "عدد المصادر الخضراء" in sec_df.columns else 0)
        opp_count = (len(sec_df.dropna(subset=["% للدعم 1"]))
                     if "% للدعم 1" in sec_df.columns else 0)
        near_sup = (len(sec_df[sec_df["الإشارة"].str.contains("قريب من الدعم", na=False)])
                    if "الإشارة" in sec_df.columns else 0)
        avg_rr = (sec_df["R/R"].dropna().mean()
                  if "R/R" in sec_df.columns else 0)

        summary_row = {col: "" for col in all_cols}
        summary_row["الرمز"] = (
            f"   ↳ متوسط المصادر: {avg_green:.2f} | نقية: {pure_count} | "
            f"فرص ممتازة: {opp_count} | قريب من الدعم: {near_sup} | "
            f"متوسط R/R: {avg_rr:.2f}"
        )
        rows.append(summary_row)
        rows.append({col: "" for col in all_cols})
    return pd.DataFrame(rows)


def build_tier_sheet(df, all_cols):
    rows = []
    tiers = [
        (6, "✨ نقية — متفقة عليها كل المصادر الستة"),
        (5, "🥈 قوية جداً — متفقة على 5 مصادر"),
        (4, "🥉 قوية — متفقة على 4 مصادر"),
        (3, "⚠️ متوسطة — متفقة على 3 مصادر"),
    ]
    for count, title in tiers:
        if "عدد المصادر الخضراء" not in df.columns:
            continue
        t_df = df[df["عدد المصادر الخضراء"] == count]
        if t_df.empty:
            continue
        rows.append({col: f"═══ {title} ({len(t_df)} سهم) ═══" if col == "الرمز" else ""
                     for col in all_cols})
        for _, r in t_df.iterrows():
            rows.append(r.to_dict())
        rows.append({col: "" for col in all_cols})
    return pd.DataFrame(rows)


# ============================================================
# 4) إثراء البيانات
# ============================================================

def enrich_dataframe(df):
    df = df.copy().reset_index(drop=True)

    if "وقف_الخسارة" in df.columns and "السعر_المعتمد" in df.columns:
        try:
            df["المخاطرة_ج.م"] = (df["السعر_المعتمد"] - df["وقف_الخسارة"]).round(3)
        except Exception:
            df["المخاطرة_ج.م"] = None
    else:
        df["المخاطرة_ج.م"] = None

    if "المقاومة الأولى" in df.columns and "السعر_المعتمد" in df.columns:
        try:
            df["المكافأة_ج.م"] = (df["المقاومة الأولى"] - df["السعر_المعتمد"]).round(3)
        except Exception:
            df["المكافأة_ج.م"] = None
    else:
        df["المكافأة_ج.م"] = None

    if "الترتيب" not in df.columns:
        df.insert(0, "الترتيب", range(1, len(df) + 1))
    else:
        df["الترتيب"] = range(1, len(df) + 1)
    return df


# ============================================================
# 5) السجل التاريخي
# ============================================================

def build_history_sheet(excel_path):
    wb = load_workbook(excel_path)
    if "السجل التاريخي" in wb.sheetnames:
        del wb["السجل التاريخي"]
    ws = wb.create_sheet("السجل التاريخي")
    ws.sheet_view.rightToLeft = True

    ws["A1"] = "📅 السجل التاريخي التراكمي"
    ws["A1"].font = Font(bold=True, size=16, color="1F4E78")
    ws.merge_cells("A1:D1")
    ws["A3"] = "📂 المسار:"
    ws["B3"] = HISTORY_FILE
    ws["A4"] = "📅 آخر تحديث:"
    ws["B4"] = datetime.now(CAIRO_TZ).strftime("%Y-%m-%d %H:%M")

    if os.path.exists(HISTORY_FILE):
        try:
            df_hist = pd.read_excel(HISTORY_FILE)
            ws["A6"] = "📊 محتوى السجل التراكمي:"
            ws["A6"].font = Font(bold=True, size=12, color="1F4E78")
            for c_idx, col_name in enumerate(df_hist.columns, start=1):
                ws.cell(row=8, column=c_idx, value=col_name).font = Font(bold=True)
            for r_idx, row in enumerate(df_hist.itertuples(index=False), start=9):
                for c_idx, val in enumerate(row, start=1):
                    if pd.notna(val):
                        ws.cell(row=r_idx, column=c_idx, value=val)
        except Exception as e:
            ws["A6"] = f"⚠️ لم يتم تحميل السجل: {e}"
    else:
        ws["A6"] = "⚠️ لا يوجد سجل تاريخي بعد"
    wb.save(excel_path)


# ============================================================
# 6) دليل الاستخدام
# ============================================================

def build_guide_sheet(excel_path):
    wb = load_workbook(excel_path)
    if "دليل الاستخدام" in wb.sheetnames:
        del wb["دليل الاستخدام"]
    ws = wb.create_sheet("دليل الاستخدام")
    ws.sheet_view.rightToLeft = True

    title_font = Font(bold=True, size=16, color="FFFFFF")
    title_fill = PatternFill("solid", fgColor="1F4E78")
    section_font = Font(bold=True, size=13, color="FFFFFF")
    section_fill = PatternFill("solid", fgColor="2E75B6")
    subsec_font = Font(bold=True, size=12, color="C00000")
    header_font = Font(bold=True, size=11, color="1F4E78")
    header_fill = PatternFill("solid", fgColor="D9E1F2")
    bold_font = Font(bold=True, size=11)

    thin = Side(style="thin", color="B7C9DC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    align_r = Alignment(horizontal="right", vertical="center", wrap_text=True)
    align_c = Alignment(horizontal="center", vertical="center", wrap_text=True)

    MAX_COL = 3
    state = {"row": 1}

    def _fill_range(r, cols, fill):
        for c in range(1, cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.fill = fill
            cell.border = border

    def title(text):
        r = state["row"]
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=MAX_COL)
        c = ws.cell(row=r, column=1, value=text)
        c.font, c.alignment = title_font, align_c
        _fill_range(r, MAX_COL, title_fill)
        ws.row_dimensions[r].height = 30
        state["row"] += 1

    def section(text):
        r = state["row"]
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=MAX_COL)
        c = ws.cell(row=r, column=1, value=text)
        c.font, c.alignment = section_font, align_r
        _fill_range(r, MAX_COL, section_fill)
        ws.row_dimensions[r].height = 24
        state["row"] += 1

    def subsection(text):
        r = state["row"]
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=MAX_COL)
        c = ws.cell(row=r, column=1, value=text)
        c.font, c.alignment = subsec_font, align_r
        state["row"] += 1

    def header(values):
        r = state["row"]
        for i in range(1, MAX_COL + 1):
            v = values[i - 1] if i - 1 < len(values) else ""
            c = ws.cell(row=r, column=i, value=v)
            c.font, c.fill = header_font, header_fill
            c.alignment, c.border = align_c, border
        state["row"] += 1

    def row(values, bold=False):
        r = state["row"]
        for i in range(1, MAX_COL + 1):
            v = values[i - 1] if i - 1 < len(values) else ""
            c = ws.cell(row=r, column=i, value=v)
            c.alignment, c.border = align_r, border
            if bold:
                c.font = bold_font
        state["row"] += 1

    def note(text):
        r = state["row"]
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=MAX_COL)
        c = ws.cell(row=r, column=1, value=text)
        c.alignment = align_r
        for cc in range(1, MAX_COL + 1):
            ws.cell(row=r, column=cc).border = border
        state["row"] += 1

    def blank():
        state["row"] += 1

    title("📖 دليل الاستخدام — Sharayia Stocks")
    blank()

    section("📋 بيانات السهم الأساسية")
    header(["البند", "الوصف", "مثال"])
    row(["الرمز", "رمز السهم في البورصة", "BIOC"])
    row(["اسم السهم", "الاسم الكامل", "جلاكسو سميثكلاين"])
    row(["التصنيف", "قطاع الشركة", "أدوية"])
    row(["عدد المصادر الخضراء", "من 6 مصادر", "6"])
    row(["المصادر المتفقة", "أسماء المصادر", "مصفّى، كاشف..."])
    blank()

    section("💰 الأسعار")
    header(["البند", "الوصف", "مثال"])
    row(["السعر_EGXBot", "من EGXBot", "291.00"])
    row(["السعر_المعتمد ⭐", "السعر النهائي", "291.07"], bold=True)
    row(["مستوى_الثقة", "جودة بيانات EGXBot", "🟢 عالية"])
    row(["المصدر_المعتمد", "المصدر المعتمد", "EGXBot"])
    blank()

    section("📅 وقت التحديث")
    header(["البند", "الوصف", "مثال"])
    row(["تاريخ_السحب", "وقت سحب البيانات", "2026-09-14 17:35"])
    row(["آخر_تحديث_EGXBot", "آخر تحديث من الموقع", "2026-09-14 17:33"])
    row(["عمر_السعر_ساعات", "كم ساعة مضت", "0.03"])
    row(["حالة_التحديث", "حديث / متوسط / قديم / قديم جدًا", "🟢 حديث"])
    blank()

    section("📊 بيانات التداول")
    header(["البند", "الوصف", "مثال"])
    row(["الافتتاح", "سعر الافتتاح", "289.10"])
    row(["الأعلى", "أعلى سعر", "299.85"])
    row(["الأدنى", "أدنى سعر", "289.00"])
    row(["حجم_التداول", "عدد الأسهم", "110800"])
    row(["القيمة السوقية", "قيمة الشركة", "5960000000"])
    blank()

    section("💼 البيانات المالية")
    header(["البند", "الوصف", "مثال"])
    row(["مكرر_الربحية (P/E)", "مكرر الربحية", "113.23"])
    row(["ربحية_السهم (EPS)", "ربحية السهم", "2.55"])
    row(["عائد_التوزيع", "نسبة التوزيع", "2.53%"])
    blank()

    section("📐 الدعوم والمقاومات")
    header(["البند", "الوصف", "مثال"])
    row(["الدعم الأول", "أدنى سعر في آخر 20 جلسة (نطاق التداول الفعلي)", "281.266"])
    row(["المقاومة الأولى", "أعلى سعر في آخر 20 جلسة (نطاق التداول الفعلي)", "375.523"])
    row(["مصدر_الدعم / مصدر_المقاومة", "من فين جاء المستوى. لو مفيش سجل أسعار مكتوب: بيانات غير كافية، والخانة تفضل فاضية", "نطاق التداول (20 جلسة)"])
    row(["المسافة_الوقف_عن_الدعم", "الفرق بالسنت بين وقف الخسارة والدعم الأول. الرقمين أساسهم مختلف: الوقف من ATR والدعم من نطاق التداول، فالمسافة بتوضح العلاقة بدل ما تُفترض", "86.01"])
    row(["ملاحظة", "وقف الخسارة = السعر - 1.5 × ATR، وبسقف سفلي عند 0.99 × الدعم. لما وقف ATR يبقى أعلى من الدعم، الوقف بيبقى فوق المستوى اللي القارئ بيفترض إنه بيحميه", "AJWA: دعم 206.40، وقف 292.41"])
    row(["% للدعم 1", "بعد السعر عن الدعم", "3.37"])
    row(["% للمقاومة 1", "بعد السعر عن المقاومة", "29.01"])
    row(["R/R ⭐", "المخاطرة/المكافأة", "8.61"])
    row(["المخاطرة_ج.م ⭐", "الفرق بالجنيه", "10.5"])
    row(["المكافأة_ج.م ⭐", "الفرق بالجنيه", "91.4"])
    blank()

    section("📊 المؤشرات الفنية")
    note("المؤشرات دي بتوصف مكان السهم بالنسبة لنطاقه وأسعاره المتوسطة، مش بتتوقع اتجاهه.")
    note("RSI 71 معناه إن السهم اتحرك كتير في وقت قصير، مش معناه إنه هينزل.")
    note("كل الأرقام هنا محسوبة من إغلاقات يومية حقيقية. السهم اللي مالهوش سجل أسعار، خاناته بتفضل فاضية مكتوب جنبها: بيانات غير كافية.")
    note("تاريخ_آخر_شمعة: تاريخ آخر شمعة في سجل السهم، يعني المؤشرات محسوبة على إغلاق أنهي يوم. لو الجلسة الأخيرة لسه مش في السجل، التقرير بيقولها. عمود عمر_السعر_ساعات بيقيس وقت سحبنا للسعر مش وقت التداول، فمتقراهوش كتأخر بيانات.")
    blank()
    subsection("📌 RSI")
    header(["القيمة", "الحالة", "التوصية"])
    row(["RSI ≥ 70", "🔴 تشبع شرائي", "احتمال هبوط"])
    row(["RSI 60-70", "🟢 قوي", "اتجاه صاعد"])
    row(["RSI 40-60", "🟡 محايد", "انتظار"])
    row(["RSI 30-40", "🟢 ضعيف", "قرب منطقة شراء"])
    row(["RSI < 30", "🟢 تشبع بيعي", "شراء قوي"])
    blank()

    subsection("📌 MACD")
    header(["الحالة", "الشرط", "التوصية"])
    row(["🟢 تقاطع صاعد قوي", "MACD فوق Signal + Histogram كبير", "شراء قوي"])
    row(["🟢 صاعد", "MACD فوق Signal", "إيجابي"])
    row(["⚪ محايد", "MACD = Signal", "انتظار"])
    row(["🔴 هابط", "MACD تحت Signal", "سلبي"])
    row(["🔴 تقاطع هابط قوي", "MACD تحت Signal + Histogram كبير", "بيع قوي"])
    blank()

    subsection("📌 المتوسطات الحركية (MA)")
    header(["المتوسط", "الفترة", "الاستخدام"])
    row(["MA_20", "20 يوم", "الاتجاه قصير المدى"])
    row(["MA_50", "50 يوم", "الاتجاه متوسط المدى"])
    row(["MA_200", "200 يوم", "الاتجاه طويل المدى"])
    blank()

    subsection("📌 Stochastic")
    header(["القيمة", "الحالة", "التوصية"])
    row(["≥ 80", "🔴 تشبع شرائي", "احتمال هبوط"])
    row(["20-80", "🟡 محايد", "انتظار"])
    row(["≤ 20", "🟢 تشبع بيعي", "احتمال صعود"])
    blank()

    subsection("📌 Fibonacci Retracement")
    header(["المستوى", "المعنى", ""])
    row(["الأساس", "مدى 52 أسبوع (أعلى وأدنى سعر في آخر 252 جلسة)",
         "الانعكاس بيتقاس من قمة أو قاع السنة، وهو الأساس المتعارف عليه"])
    row(["Fib_236", "انعكاس ضعيف", ""])
    row(["Fib_382", "انعكاس متوسط", ""])
    row(["Fib_500", "منتصف النطاق", ""])
    row(["Fib_618", "انعكاس قوي (الأهم)", ""])
    row(["Fib_786", "انعكاس قوي جدًا", ""])
    blank()

    section("🎯 الإشارات")
    header(["الإشارة", "الشرط", "التوصية"])
    row(["🟢🟢 فرصة ممتازة", "قريب جدًا من الدعم (≤ 1%)", "شراء قوي"])
    row(["🟢 قريب من الدعم", "قريب من الدعم (1-3%)", "شراء"])
    row(["🟡 متوسط", "محايد (3-5%)", "انتظار"])
    row(["🟠 قريب من المقاومة", "قريب من المقاومة (2-5%)", "حذر"])
    row(["🔴🔴 تحذير مقاومة", "قريب جدًا من المقاومة (≤ 2%)", "بيع"])
    row(["⚪ محايد", "لا إشارة", "لا شيء"])
    row(["🟡 قريب من الدعم لكن سيولة ضعيفة", "قريب من الدعم، ومتوسط قيمة تداوله اليومية أقل من الحد", "الفكرة الفنية موجودة، لكن الشراء والبيع في حجم معقول صعب"])
    blank()
    note("حد السيولة: السهم يعتبر قابل للتداول لو متوسط قيمة التداول اليومية في آخر 10 جلسات 2,000,000 جنيه أو أكتر. الرقم ده هو العشير الأدنى في البورصة، ومعناه إن أمر بـ100 ألف جنيه يبقى 5% من يوم تداول عادي، وأي أمر أصغر يبقى 2% أو أقل. قبل كده كان الفلتر بيعد الأسهم مش الفلوس، و50 ألف سهم كانت تساوي 10,250 جنيه لأرخص سهم و65 مليون جنيه لأغلاهم.")
    blank()

    section("📊 مستويات الثقة")
    header(["المستوى", "الشرط", "الدقة"])
    row(["🟢🟢 ممتازة", "مصدران متطابقان (فرق < 1%)", "دقة عالية جدًا"])
    row(["🟢 عالية", "تطابق جزئي (فرق 1-3%)", "دقة عالية"])
    row(["🟡 متوسطة", "فرق كبير (> 3%)", "دقة متوسطة"])
    row(["🟠 منخفضة", "مصدر واحد فقط", "دقة منخفضة"])
    blank()

    section("✨ الأسهم النقية")
    header(["الفئة", "الشرط", "العدد"])
    row(["✨ نقية (6/6)", "كل المصادر موافقة", "18 سهم"])
    row(["🥈 قوية جدًا (5/6)", "5 مصادر موافقة", "21 سهم"])
    row(["🥉 قوية (4/6)", "4 مصادر موافقة", "31 سهم"])
    row(["✅ مقبولة (3/6)", "3 مصادر موافقة", "14 سهم"])
    blank()

    section("🤖 أوامر بوت تلجرام")
    header(["الأمر", "الوظيفة", "المثال"])
    tg = [
        ("/start", "ترحيب", "/start"), ("/help", "الأوامر", "/help"),
        ("/search CODE", "🔍 بحث شامل", "/search KRDI"),
        ("/price CODE", "💰 السعر", "/price BIOC"),
        ("/stock CODE", "📈 تفاصيل كاملة", "/stock AMOC"),
        ("/tech CODE", "📊 مؤشرات فنية", "/tech BIOC"),
        ("/volume CODE", "📦 فوليوم", "/volume KRDI"),
        ("/pure", "✨ الأسهم النقية", "/pure"),
        ("/opportunities", "🟢🟢 فرص ممتازة", "/opportunities"),
        ("/warnings", "🔴 تحذيرات مقاومة", "/warnings"),
        ("/top", "🏆 أفضل 10 R/R", "/top"),
        ("/sector NAME", "🏭 قطاع", "/sector أدوية"),
        ("/history CODE", "📅 تاريخ 30 يوم", "/history BIOC"),
        ("/stats", "📊 إحصائيات", "/stats"),
        ("/update", "🔄 تحديث فوري", "/update"),
        ("/about", "ℹ️ عن المشروع", "/about"),
    ]
    for cmd in tg:
        row(list(cmd))
    blank()

    section("🔤 اختصارات")
    header(["الاختصار", "المعنى", "مثال"])
    row(["K", "ألف", "110.8K = 110,800"])
    row(["M", "مليون", "27.46M = 27,460,000"])
    row(["B", "مليار", "5.96B = 5,960,000,000"])
    row(["R/R", "Risk/Reward", "المخاطرة/المكافأة"])
    row(["MA", "Moving Average", "المتوسط الحركي"])
    row(["RSI", "Relative Strength Index", "مؤشر القوة النسبية"])
    row(["MACD", "MACD", "تقاطع المتوسطات"])
    row(["P/E", "Price/Earnings", "مكرر الربحية"])
    row(["EPS", "Earnings/Share", "ربحية السهم"])
    blank()

    section("📝 ملاحظات مهمة")
    for n in [
        "• الأرقام الكبيرة: تُعرض K/M/B في Excel تلقائيًا",
        "• عمر السعر: أقل من 6 ساعات = حديث ✅",
        "• إشارة محايدة: لا يوجد دعم/مقاومة قريبة",
        "• R/R عالي: أكبر من 2 = فرصة ممتازة",
        "• المؤشرات الفنية: تقديرية بناءً على EGXBot",
    ]:
        note(n)

    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 55
    ws.column_dimensions["C"].width = 30
    wb.save(excel_path)
    print("✅ [Guide] Built user guide sheet.")


# ============================================================
# 7) ورقة "تنبيهات ذكية" (آمنة)
# ============================================================

def build_smart_alerts_sheet(excel_path, df):
    wb = load_workbook(excel_path)
    if "تنبيهات ذكية" in wb.sheetnames:
        del wb["تنبيهات ذكية"]
    ws = wb.create_sheet("تنبيهات ذكية")
    ws.sheet_view.rightToLeft = True

    ws["A1"] = "🚨 تنبيهات ذكية — الأسهم التي تحتاج نظرة سريعة"
    ws["A1"].font = Font(bold=True, size=16, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="C00000")
    ws.merge_cells("A1:F1")
    ws.row_dimensions[1].height = 32
    ws["A2"] = f"📅 آخر تحديث: {datetime.now(CAIRO_TZ).strftime('%Y-%m-%d %H:%M')}"
    ws["A3"] = f"📊 إجمالي الأسهم المفحوصة: {len(df)}"

    alerts = []

    try:
        if "RSI" in df.columns and not df["RSI"].dropna().empty:
            for _, r in df[df["RSI"] >= 80].iterrows():
                alerts.append(["🔴 RSI تشبع شرائي شديد", r.get("الرمز", ""),
                               r.get("اسم السهم", ""), r.get("RSI", ""),
                               "احتمال تصحيح قريب",
                               f"{r.get('RSI', 0):.1f}"])
            for _, r in df[df["RSI"] <= 30].iterrows():
                alerts.append(["🟢 RSI تشبع بيعي — فرصة", r.get("الرمز", ""),
                               r.get("اسم السهم", ""), r.get("RSI", ""),
                               "احتمال صعود قريب",
                               f"{r.get('RSI', 0):.1f}"])
    except Exception as e:
        print(f"⚠️  [Alerts] RSI section: {e}")

    try:
        if "MACD_حالة" in df.columns:
            macd_str = df["MACD_حالة"].astype(str)
            for _, r in df[macd_str.str.contains("هابط قوي", na=False)].iterrows():
                alerts.append(["🔻 MACD تقاطع هابط قوي", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               r.get("MACD_Histogram", ""),
                               "زخم سلبي قوي — الحذر",
                               f"Hist={r.get('MACD_Histogram', '')}"])
            for _, r in df[macd_str.str.contains("صاعد قوي", na=False)].iterrows():
                alerts.append(["📈 MACD تقاطع صاعد قوي", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               r.get("MACD_Histogram", ""),
                               "زخم إيجابي قوي",
                               f"Hist={r.get('MACD_Histogram', '')}"])
    except Exception as e:
        print(f"⚠️  [Alerts] MACD section: {e}")

    try:
        if "R/R" in df.columns and "الإشارة" in df.columns:
            m = df[(df["R/R"] >= 5) &
                   (df["الإشارة"].astype(str).str.contains("قريب من الدعم", na=False))]
            for _, r in m.iterrows():
                alerts.append(["⭐ R/R ممتاز + قريب من الدعم", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               f"R/R={r.get('R/R', '')}",
                               "فرصة قوية جدًا", f"{r.get('الإشارة', '')}"])
    except Exception as e:
        print(f"⚠️  [Alerts] R/R section: {e}")

    try:
        if "حجم_التداول" in df.columns and "السعر_المعتمد" in df.columns:
            for _, r in df[(df["حجم_التداول"] < 50000) &
                           (df["السعر_المعتمد"] > 5)].iterrows():
                alerts.append(["💧 سيولة ضعيفة (حجم < 50K)", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               r.get("حجم_التداول", ""),
                               "خطر عدم القدرة على البيع",
                               f"حجم={r.get('حجم_التداول', '')}"])
            for _, r in df[df["حجم_التداول"] > 10_000_000].iterrows():
                alerts.append(["🔥 سيولة ضخمة (> 10M)", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               r.get("حجم_التداول", ""),
                               "اهتمام قوي بالسهم",
                               f"حجم={r.get('حجم_التداول', '')}"])
    except Exception as e:
        print(f"⚠️  [Alerts] Volume section: {e}")

    try:
        if "MA_200_diff" in df.columns:
            for _, r in df[df["MA_200_diff"] >= 50].iterrows():
                alerts.append(["📈 فوق MA_200 بـ 50%+", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               f"{r.get('MA_200_diff', '')}%",
                               "خطر تصحيح محتمل", "مبالغ فيه"])
            for _, r in df[df["MA_200_diff"] <= -20].iterrows():
                alerts.append(["📉 تحت MA_200 بـ 20%-", r.get("الرمز", ""),
                               r.get("اسم السهم", ""),
                               f"{r.get('MA_200_diff', '')}%",
                               "احتمال ارتداد", "منطقة شراء محتملة"])
    except Exception as e:
        print(f"⚠️  [Alerts] MA_200 section: {e}")

    headers = ["نوع التنبيه", "الرمز", "اسم السهم", "القيمة", "المعنى", "ملاحظة"]
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=5, column=i, value=h)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="C00000")
        c.alignment = Alignment(horizontal="center", vertical="center")

    for r_idx, alert in enumerate(alerts, start=6):
        for c_idx, val in enumerate(alert, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.border = Border(
                left=Side(style="thin", color="D9D9D9"),
                right=Side(style="thin", color="D9D9D9"),
                top=Side(style="thin", color="D9D9D9"),
                bottom=Side(style="thin", color="D9D9D9"),
            )
            cell.alignment = Alignment(horizontal="right", vertical="center",
                                        wrap_text=True)

    if not alerts:
        ws.cell(row=6, column=1,
                value="✨ لا توجد تنبيهات حرجة اليوم — السوق مستقر.")

    widths = [28, 10, 32, 16, 28, 22]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    wb.save(excel_path)
    print(f"✅ [Alerts] Built smart alerts sheet ({len(alerts)} alert).")


# ============================================================
# 8) ورقة "تغيّرات اليوم"
# ============================================================

def build_daily_changes_sheet(excel_path, df_today, df_prev):
    wb = load_workbook(excel_path)
    if "تغيّرات اليوم" in wb.sheetnames:
        del wb["تغيّرات اليوم"]
    ws = wb.create_sheet("تغيّرات اليوم")
    ws.sheet_view.rightToLeft = True

    ws["A1"] = "📊 تغيّرات اليوم مقارنة بآخر يوم مسجّل"
    ws["A1"].font = Font(bold=True, size=16, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="7030A0")
    ws.merge_cells("A1:H1")
    ws.row_dimensions[1].height = 32
    ws["A2"] = f"📅 اليوم: {datetime.now(CAIRO_TZ).strftime('%Y-%m-%d')}"

    # فحص الأعمدة
    needed = ["الرمز", "اسم السهم", "السعر_المعتمد", "حجم_التداول"]
    missing = [c for c in needed if c not in df_today.columns]
    if missing:
        ws["A4"] = f"⚠️ أعمدة ناقصة: {missing}"
        ws["A4"].font = Font(bold=True, color="C00000")
        wb.save(excel_path)
        print(f"⚠️  [Daily] Missing columns: {missing}")
        return

    if df_prev is None or df_prev.empty:
        ws["A4"] = "⚠️ لا توجد بيانات سابقة للمقارنة (أول تشغيل)."
        ws["A4"].font = Font(bold=True, color="C00000")
        wb.save(excel_path)
        print("⚠️  [Daily] No previous data for comparison.")
        return

    prev_date = (df_prev["تاريخ_التسجيل"].iloc[0]
                 if "تاريخ_التسجيل" in df_prev.columns else "?")
    ws["A3"] = f"📅 اليوم السابق: {prev_date}"

    try:
        merged = df_today[["الرمز", "اسم السهم", "السعر_المعتمد",
                            "حجم_التداول"]].merge(
            df_prev[["الرمز", "السعر_المعتمد", "حجم_التداول"]],
            on="الرمز", how="left", suffixes=("", "_أمس")
        )

        merged["التغير_ج.م"] = (merged["السعر_المعتمد"] -
                                merged["السعر_المعتمد_أمس"]).round(3)
        merged["التغير_%"] = (
            merged["التغير_ج.م"] / merged["السعر_المعتمد_أمس"] * 100
        ).round(2)
        merged["حالة"] = merged.apply(
            lambda r: "🆕 جديد" if pd.isna(r["السعر_المعتمد_أمس"])
            else ("📈 صعود" if r["التغير_ج.م"] > 0
                  else ("📉 هبوط" if r["التغير_ج.م"] < 0 else "⚪ ثابت")),
            axis=1
        )
    except Exception as e:
        ws["A4"] = f"⚠️ فشل الدمج: {e}"
        ws["A4"].font = Font(bold=True, color="C00000")
        wb.save(excel_path)
        print(f"⚠️  [Daily] Merge failed: {e}")
        return

    headers = ["الرمز", "اسم السهم", "سعر اليوم", "سعر أمس",
               "التغير (ج.م)", "التغير %", "الحالة"]

    def write_section(start_row, title_text, title_color, df_section):
        r = start_row
        ws.cell(row=r, column=1, value=title_text).font = Font(
            bold=True, size=13, color="FFFFFF"
        )
        ws.cell(row=r, column=1).fill = PatternFill("solid", fgColor=title_color)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
        r += 1
        for i, h in enumerate(headers, start=1):
            c = ws.cell(row=r, column=i, value=h)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E78")
            c.alignment = Alignment(horizontal="center", vertical="center")
        r += 1
        for _, row in df_section.iterrows():
            vals = [row["الرمز"], row["اسم السهم"], row["السعر_المعتمد"],
                    row["السعر_المعتمد_أمس"], row["التغير_ج.م"],
                    row["التغير_%"], row["حالة"]]
            for i, v in enumerate(vals, start=1):
                ws.cell(row=r, column=i, value=v).alignment = Alignment(
                    horizontal="right", vertical="center"
                )
            r += 1
        return r + 1

    top_gainers = merged.dropna(subset=["التغير_ج.م"]).sort_values(
        "التغير_ج.م", ascending=False
    ).head(15)
    top_losers = merged.dropna(subset=["التغير_ج.م"]).sort_values(
        "التغير_ج.م", ascending=True
    ).head(15)

    next_r = write_section(5, "🏆 أعلى 15 سهم ارتفاعًا", "006100", top_gainers)
    next_r = write_section(next_r, "💔 أعلى 15 سهم هبوطًا", "C00000", top_losers)

    new_stocks = merged[merged["السعر_المعتمد_أمس"].isna()]
    if not new_stocks.empty:
        ws.cell(row=next_r, column=1,
                value=f"🆕 أسهم جديدة ({len(new_stocks)})").font = Font(
            bold=True, size=13, color="1F4E78"
        )
        ws.cell(row=next_r, column=1).fill = PatternFill("solid", fgColor="D9E1F2")
        ws.merge_cells(start_row=next_r, start_column=1,
                       end_row=next_r, end_column=7)
        next_r += 1
        for _, row in new_stocks.iterrows():
            ws.cell(row=next_r, column=1, value=row["الرمز"])
            ws.cell(row=next_r, column=2, value=row["اسم السهم"])
            ws.cell(row=next_r, column=3, value=row["السعر_المعتمد"])
            ws.cell(row=next_r, column=7, value="🆕 جديد")
            next_r += 1

    widths = [10, 30, 14, 14, 14, 12, 14]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    wb.save(excel_path)
    print(f"✅ [Daily] Built daily changes sheet ({len(merged)} rows).")


# ============================================================
# 9) الداشبورد الاحترافي (آمن ضد الأعمدة الناقصة)
# ============================================================

def build_dashboard(excel_path, df, chart_path):
    """داشبورد احترافي مع KPI Cards + روابط سريعة (نسخة آمنة)."""

    def safe_count(cond_fn, default=0):
        try:
            return int(cond_fn())
        except Exception:
            return default

    def safe_mean(col, fmt="{:.2f}", default="—"):
        try:
            if col not in df.columns or df[col].dropna().empty:
                return default
            return fmt.format(df[col].dropna().mean())
        except Exception:
            return default

    def safe_sum_str(col, scale=1e9, fmt="{:.1f}B", default="—"):
        try:
            if col not in df.columns or df[col].dropna().empty:
                return default
            return fmt.format(df[col].dropna().sum() / scale)
        except Exception:
            return default

    wb = load_workbook(excel_path)
    if "Dashboard" in wb.sheetnames:
        del wb["Dashboard"]
    ws = wb.create_sheet("Dashboard", 0)
    ws.sheet_view.rightToLeft = True

    # ==== Title ====
    ws.merge_cells("B1:H1")
    c = ws["B1"]
    c.value = "📊 لوحة التحليل الفني للأسهم الشرعية"
    c.font = Font(bold=True, size=22, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor="1F4E78")
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 45

    ws["B2"] = f"📅 تاريخ التحليل: {datetime.now(CAIRO_TZ).strftime('%Y-%m-%d %H:%M')}"
    ws["B2"].font = Font(size=11, italic=True, color="595959")

    # ==== KPIs (كل حاجة آمنة) ====
    n_pure = (safe_count(lambda: (df["عدد المصادر الخضراء"] == 6).sum())
              if "عدد المصادر الخضراء" in df.columns else 0)
    n_opp = (safe_count(lambda: df["الإشارة"].astype(str)
                        .str.contains("فرصة ممتازة", na=False).sum())
             if "الإشارة" in df.columns else 0)
    n_warn = (safe_count(lambda: df["الإشارة"].astype(str)
                         .str.contains("تحذير", na=False).sum())
              if "الإشارة" in df.columns else 0)
    n_sectors = df["التصنيف"].nunique() if "التصنيف" in df.columns else 0

    kpis = [
        ("📊 إجمالي الأسهم", len(df), "1F4E78"),
        ("✨ نقية (6/6)", n_pure, "00B050"),
        ("🟢🟢 فرص ممتازة", n_opp, "2E7D32"),
        ("🔴 تحذيرات مقاومة", n_warn, "C00000"),
        ("⭐ متوسط R/R", safe_mean("R/R", "{:.2f}"), "7030A0"),
        ("📈 متوسط RSI", safe_mean("RSI", "{:.1f}"), "E36C0A"),
        ("🏭 عدد القطاعات", n_sectors, "00B0F0"),
        ("💰 إجمالي القيمة السوقية", safe_sum_str("القيمة السوقية"), "548235"),
    ]

    row_start = 4
    for i, (label, value, color) in enumerate(kpis):
        col = 2 + (i % 4) * 2
        r = row_start + (i // 4) * 3

        lc = ws.cell(row=r, column=col, value=label)
        lc.font = Font(bold=True, size=10, color="FFFFFF")
        lc.fill = PatternFill("solid", fgColor=color)
        lc.alignment = Alignment(horizontal="center", vertical="center")
        ws.merge_cells(start_row=r, start_column=col, end_row=r, end_column=col + 1)
        ws.row_dimensions[r].height = 22

        vc = ws.cell(row=r + 1, column=col, value=value)
        vc.font = Font(bold=True, size=16, color=color)
        vc.alignment = Alignment(horizontal="center", vertical="center")
        ws.merge_cells(start_row=r + 1, start_column=col,
                       end_row=r + 1, end_column=col + 1)
        ws.row_dimensions[r + 1].height = 30

    # ==== Hyperlinks ====
    links_row = row_start + 7
    ws.cell(row=links_row, column=2, value="🔗 روابط سريعة:").font = Font(
        bold=True, size=12, color="1F4E78"
    )
    quick_links = [
        ("فرص الشراء", "فرص الشراء"),
        ("تحذير مقاومة", "تحذير مقاومة"),
        ("أفضل R-R", "أفضل R-R"),
        ("الأسهم النقية", "الأسهم النقية"),
        ("تنبيهات ذكية", "تنبيهات ذكية"),
        ("تغيّرات اليوم", "تغيّرات اليوم"),
        ("السجل التاريخي", "السجل التاريخي"),
        ("دليل الاستخدام", "دليل الاستخدام"),
    ]
    for i, (label, sheet_name) in enumerate(quick_links):
        r = links_row + 1 + i
        cell = ws.cell(row=r, column=2, value=f"→ {label}")
        cell.hyperlink = f"#'{sheet_name}'!A1"
        cell.font = Font(color="0563C1", underline="single", bold=True, size=11)

    # ==== Chart ====
    if os.path.exists(chart_path):
        try:
            img = XLImage(chart_path)
            img.width = 900
            img.height = 675
            ws.add_image(img, "D20")
        except Exception as e:
            print(f"⚠️  [Dashboard] Chart load failed: {e}")

    ws.column_dimensions["A"].width = 3
    for c_letter in "BCDEFGHI":
        ws.column_dimensions[c_letter].width = 16
    ws.row_dimensions[2].height = 20

    wb.save(excel_path)
    print("✅ [Dashboard] Built interactive dashboard.")


# ============================================================
# 10) التنسيق الشرطي الشامل (آمن)
# ============================================================

def format_excel(excel_path):
    wb = load_workbook(excel_path)

    DATA_SHEETS = [
        "البيانات الكاملة", "فرص الشراء", "تحذير مقاومة",
        "أفضل R-R", "الأسهم النقية", "حسب القطاع", "حسب الفئة",
        "تنبيهات ذكية",
    ]

    thin = Side(style="thin", color="D9D9D9")
    BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
    ALIGN_C = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ALIGN_R = Alignment(horizontal="right", vertical="center", wrap_text=False)

    HDR_FONT = Font(bold=True, size=11, color="FFFFFF")
    HDR_FILL = PatternFill("solid", fgColor="1F4E78")

    GREEN_DARK = PatternFill("solid", fgColor="00B050")
    GREEN_LIGHT = PatternFill("solid", fgColor="92D050")
    YELLOW = PatternFill("solid", fgColor="FFEB9C")
    ORANGE = PatternFill("solid", fgColor="FFC000")
    RED = PatternFill("solid", fgColor="FF0000")
    GRAY = PatternFill("solid", fgColor="A6A6A6")
    ZEBRA = PatternFill("solid", fgColor="F7F9FC")

    BOLD_WHITE = Font(bold=True, color="FFFFFF")
    GREEN_TXT = Font(bold=True, color="006100")
    RED_TXT = Font(bold=True, color="9C0006")

    for sheet_name in DATA_SHEETS:
        if sheet_name not in wb.sheetnames:
            continue
        try:
            ws = wb[sheet_name]
            ws.sheet_view.rightToLeft = True

            max_col, max_row = ws.max_column, ws.max_row
            HDR_ROW = 1

            for c in range(1, max_col + 1):
                cell = ws.cell(row=HDR_ROW, column=c)
                cell.font, cell.fill = HDR_FONT, HDR_FILL
                cell.alignment, cell.border = ALIGN_C, BORDER
            ws.row_dimensions[HDR_ROW].height = 40

            ws.freeze_panes = ws.cell(row=HDR_ROW + 1, column=3)
            ws.auto_filter.ref = f"A{HDR_ROW}:{get_column_letter(max_col)}{max_row}"

            col_map = {}
            for c in range(1, max_col + 1):
                v = ws.cell(row=HDR_ROW, column=c).value
                if v:
                    col_map[str(v).strip()] = get_column_letter(c)

            width_map = {
                "الترتيب": 7, "الرمز": 9, "اسم السهم": 26, "التصنيف": 13,
                "المصادر المتفقة": 38, "المصدر_المعتمد": 20,
                "مصدر_الدعم": 20, "مصدر_المقاومة": 22,
                "آخر_تحديث_EGXBot": 17, "تاريخ_السحب": 17,
                "القيمة السوقية": 15, "حجم_التداول": 15, "الإشارة": 24,
                "RSI_حالة": 15, "MACD_حالة": 20, "Stochastic_حالة": 15,
                "الاتجاه": 15, "حالة_التحديث": 12, "مستوى_الثقة": 12,
                "التقييم_الفني": 10, "المخاطرة_ج.م": 13, "المكافأة_ج.م": 13,
                "R/R": 10,
            }
            for c in range(1, max_col + 1):
                v = ws.cell(row=HDR_ROW, column=c).value
                if not v:
                    continue
                ws.column_dimensions[get_column_letter(c)].width = width_map.get(
                    str(v).strip(), 13
                )

            TEXT_COLS = {"اسم السهم", "المصادر المتفقة", "المصدر_المعتمد",
                         "مصدر_الدعم", "مصدر_المقاومة"}
            for r in range(HDR_ROW + 1, max_row + 1):
                for c in range(1, max_col + 1):
                    cell = ws.cell(row=r, column=c)
                    if cell.value is None:
                        continue
                    cell.border = BORDER
                    h = ws.cell(row=HDR_ROW, column=c).value
                    cell.alignment = ALIGN_R if h in TEXT_COLS else ALIGN_C

            # Zebra
            for r in range(HDR_ROW + 1, max_row + 1):
                if r % 2 == 0:
                    for c in range(1, max_col + 1):
                        if ws.cell(row=r, column=c).value is not None:
                            ws.cell(row=r, column=c).fill = ZEBRA

            def cf(col_name, rules):
                if col_name not in col_map:
                    return
                rng = f"{col_map[col_name]}{HDR_ROW+1}:{col_map[col_name]}{max_row}"
                for rule in rules:
                    ws.conditional_formatting.add(rng, rule)

            cf("عدد المصادر الخضراء", [
                CellIsRule(operator="equal", formula=["6"],
                           fill=GREEN_DARK, font=BOLD_WHITE),
                CellIsRule(operator="equal", formula=["5"], fill=GREEN_LIGHT),
                CellIsRule(operator="equal", formula=["4"], fill=YELLOW),
                CellIsRule(operator="equal", formula=["3"], fill=ORANGE),
            ])

            if "الإشارة" in col_map:
                L = col_map["الإشارة"]
                cf("الإشارة", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("فرصة ممتازة",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قريب جداً من المقاومة",{L}{HDR_ROW+1}))'],
                                fill=RED, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قريب من المقاومة",{L}{HDR_ROW+1}))'],
                                fill=ORANGE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قريب من الدعم",{L}{HDR_ROW+1}))'],
                                fill=GREEN_LIGHT),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("متوسط",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("محايد",{L}{HDR_ROW+1}))'],
                                fill=GRAY),
                ])

            if "مستوى_الثقة" in col_map:
                L = col_map["مستوى_الثقة"]
                cf("مستوى_الثقة", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("ممتازة",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("عالية",{L}{HDR_ROW+1}))'],
                                fill=GREEN_LIGHT),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("متوسطة",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("منخفضة",{L}{HDR_ROW+1}))'],
                                fill=ORANGE),
                ])

            cf("RSI", [ColorScaleRule(
                start_type="num", start_value=0, start_color="63BE7B",
                mid_type="num", mid_value=50, mid_color="FFEB84",
                end_type="num", end_value=100, end_color="F8696B",
            )])

            if "RSI_حالة" in col_map:
                L = col_map["RSI_حالة"]
                cf("RSI_حالة", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("تشبع شرائي",{L}{HDR_ROW+1}))'],
                                fill=RED, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("تشبع بيعي",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قوي",{L}{HDR_ROW+1}))'],
                                fill=GREEN_LIGHT),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("محايد",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                ])

            if "MACD_حالة" in col_map:
                L = col_map["MACD_حالة"]
                cf("MACD_حالة", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("هابط قوي",{L}{HDR_ROW+1}))'],
                                fill=RED, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("صاعد قوي",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("هابط",{L}{HDR_ROW+1}))'],
                                fill=ORANGE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("صاعد",{L}{HDR_ROW+1}))'],
                                fill=GREEN_LIGHT),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("محايد",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                ])

            if "الاتجاه" in col_map:
                L = col_map["الاتجاه"]
                cf("الاتجاه", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("صاعد قوي",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("صاعد",{L}{HDR_ROW+1}))'],
                                fill=GREEN_LIGHT),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("متذبذب",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("هابط",{L}{HDR_ROW+1}))'],
                                fill=ORANGE),
                ])

            if "Stochastic_حالة" in col_map:
                L = col_map["Stochastic_حالة"]
                cf("Stochastic_حالة", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("تشبع شرائي",{L}{HDR_ROW+1}))'],
                                fill=RED, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("تشبع بيعي",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("محايد",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                ])

            if "حالة_التحديث" in col_map:
                L = col_map["حالة_التحديث"]
                cf("حالة_التحديث", [
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("حديث",{L}{HDR_ROW+1}))'],
                                fill=GREEN_DARK, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("متوسط",{L}{HDR_ROW+1}))'],
                                fill=YELLOW),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قديم جدًا",{L}{HDR_ROW+1}))'],
                                fill=RED, font=BOLD_WHITE),
                    FormulaRule(formula=[f'ISNUMBER(SEARCH("قديم",{L}{HDR_ROW+1}))'],
                                fill=ORANGE),
                ])

            cf("R/R", [ColorScaleRule(
                start_type="num", start_value=0, start_color="FFFFFF",
                mid_type="num", mid_value=2, mid_color="FFEB9C",
                end_type="num", end_value=15, end_color="00B050",
            )])

            cf("% للدعم 1", [
                CellIsRule(operator="lessThanOrEqual", formula=["1"],
                           fill=GREEN_DARK, font=BOLD_WHITE),
                CellIsRule(operator="between", formula=["1", "3"], fill=GREEN_LIGHT),
                CellIsRule(operator="between", formula=["3", "5"], fill=YELLOW),
                CellIsRule(operator="greaterThan", formula=["5"],
                           fill=PatternFill("solid", fgColor="F2F2F2")),
            ])

            cf("% للمقاومة 1", [
                CellIsRule(operator="lessThanOrEqual", formula=["2"],
                           fill=RED, font=BOLD_WHITE),
                CellIsRule(operator="between", formula=["2", "5"], fill=ORANGE),
                CellIsRule(operator="between", formula=["5", "10"], fill=YELLOW),
                CellIsRule(operator="greaterThan", formula=["10"],
                           fill=PatternFill("solid", fgColor="C6EFCE")),
            ])

            if "حجم_التداول" in col_map:
                L = col_map["حجم_التداول"]
                ws.conditional_formatting.add(
                    f"{L}{HDR_ROW+1}:{L}{max_row}",
                    DataBarRule(start_type="min", end_type="max",
                                color="4A90E2", showValue=True),
                )

            if "MACD_Histogram" in col_map:
                cf("MACD_Histogram", [
                    CellIsRule(operator="greaterThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="C6EFCE"),
                               font=GREEN_TXT),
                    CellIsRule(operator="lessThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="FFC7CE"),
                               font=RED_TXT),
                ])

            for name in ("MA_20_diff", "MA_50_diff", "MA_200_diff"):
                cf(name, [
                    CellIsRule(operator="greaterThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="E2EFDA")),
                    CellIsRule(operator="lessThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="FCE4D6")),
                ])

            if "% التغير_EGXBot" in col_map:
                cf("% التغير_EGXBot", [
                    CellIsRule(operator="greaterThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="C6EFCE"),
                               font=GREEN_TXT),
                    CellIsRule(operator="lessThan", formula=["0"],
                               fill=PatternFill("solid", fgColor="FFC7CE"),
                               font=RED_TXT),
                ])

            cf("المخاطرة_ج.م", [
                CellIsRule(operator="lessThan", formula=["0"],
                           fill=PatternFill("solid", fgColor="F2F2F2")),
                CellIsRule(operator="greaterThan", formula=["10"],
                           fill=PatternFill("solid", fgColor="FFC7CE"),
                           font=RED_TXT),
            ])
            cf("المكافأة_ج.م", [
                CellIsRule(operator="greaterThan", formula=["0"],
                           fill=PatternFill("solid", fgColor="E2EFDA"),
                           font=GREEN_TXT),
                CellIsRule(operator="lessThan", formula=["0"],
                           fill=PatternFill("solid", fgColor="FCE4D6")),
            ])

            if "الترتيب" in col_map:
                L = col_map["الترتيب"]
                cf("الترتيب", [
                    CellIsRule(operator="equal", formula=["1"],
                               fill=PatternFill("solid", fgColor="FFD700"),
                               font=Font(bold=True, color="7F6000")),
                    CellIsRule(operator="equal", formula=["2"],
                               fill=PatternFill("solid", fgColor="C0C0C0"),
                               font=Font(bold=True, color="404040")),
                    CellIsRule(operator="equal", formula=["3"],
                               fill=PatternFill("solid", fgColor="CD7F32"),
                               font=Font(bold=True, color="FFFFFF")),
                ])

            try:
                ws.page_setup.orientation = "landscape"
                ws.page_setup.fitToWidth = 1
                ws.page_setup.fitToHeight = 0
                ws.sheet_properties.pageSetUpPr.fitToPage = True
                ws.print_title_rows = f"{HDR_ROW}:{HDR_ROW}"
            except Exception:
                pass

        except Exception as e:
            print(f"⚠️  [Format] Sheet '{sheet_name}' error: {e}")
            continue

    # Tab colors
    tab_colors = {
        "Dashboard": "1F4E78",
        "البيانات الكاملة": "2E75B6",
        "فرص الشراء": "00B050",
        "تحذير مقاومة": "FF0000",
        "أفضل R-R": "7030A0",
        "الأسهم النقية": "FFC000",
        "حسب القطاع": "00B0F0",
        "حسب الفئة": "92D050",
        "تنبيهات ذكية": "C00000",
        "تغيّرات اليوم": "7030A0",
        "السجل التاريخي": "A6A6A6",
        "دليل الاستخدام": "548235",
    }
    for sname, color in tab_colors.items():
        if sname in wb.sheetnames:
            try:
                wb[sname].sheet_properties.tabColor = color
            except Exception:
                pass

    # ترتيب الأوراق
    desired_order = [
        "Dashboard", "البيانات الكاملة", "فرص الشراء", "تحذير مقاومة",
        "أفضل R-R", "الأسهم النقية", "تنبيهات ذكية", "تغيّرات اليوم",
        "حسب القطاع", "حسب الفئة", "السجل التاريخي", "دليل الاستخدام",
    ]
    ordered = [s for s in desired_order if s in wb.sheetnames]
    for s in wb.sheetnames:
        if s not in ordered:
            ordered.append(s)
    try:
        wb._sheets = [wb[s] for s in ordered]
    except Exception:
        pass

    wb.save(excel_path)
    print("✅ [Format] Applied professional formatting + conditional rules.")


# ============================================================
# 11) الوظيفة الرئيسية
# ============================================================

def build_all_excel(df):
    print("📊 Building Excel file & Updating History...")
    print(f"📋 الأعمدة المتاحة: {list(df.columns)}")

    df_history, df_prev = append_daily_history(df)

    df_full = enrich_dataframe(df)

    df_opp = df.dropna(subset=["% للدعم 1"]).copy() \
        if "% للدعم 1" in df.columns else df.copy()
    if "% للدعم 1" in df_opp.columns:
        df_opp = df_opp.sort_values("% للدعم 1").head(40).reset_index(drop=True)
    df_opp = enrich_dataframe(df_opp)

    df_warn = df.dropna(subset=["% للمقاومة 1"]).copy() \
        if "% للمقاومة 1" in df.columns else df.copy()
    if "% للمقاومة 1" in df_warn.columns:
        df_warn = df_warn.sort_values("% للمقاومة 1").head(40).reset_index(drop=True)
    df_warn = enrich_dataframe(df_warn)

    if "R/R" in df.columns:
        df_rr = df.dropna(subset=["R/R"]).copy()
        df_rr = df_rr[df_rr["R/R"] > 0].sort_values(
            "R/R", ascending=False
        ).head(40).reset_index(drop=True)
    else:
        df_rr = df.head(40).copy().reset_index(drop=True)
    df_rr = enrich_dataframe(df_rr)

    if "عدد المصادر الخضراء" in df.columns:
        df_pure = df[df["عدد المصادر الخضراء"] == 6].copy().reset_index(drop=True)
    else:
        df_pure = df.copy().reset_index(drop=True)
    df_pure = enrich_dataframe(df_pure)

    # سكشن منفصل: قريب من الدعم لكن سيولة ضعيفة. الحقيقة الفنية والحقيقة
    # المالية مختلفتين، وخلطهم بيضيع المعلومة. العمود المهم هنا قيمة التداول.
    if "الإشارة" in df.columns:
        df_weak = df[df["الإشارة"].astype(str).str.contains("سيولة ضعيفة", na=False)].copy()
        weak_cols = [c for c in ("الرمز", "اسم السهم", "السعر_المعتمد", "الدعم الأول",
                                 "المقاومة الأولى", "% للدعم 1", "R/R", "قيمة_التداول",
                                 "متوسط_قيمة_التداول_10", "RSI", "حجم_التداول")
                     if c in df_weak.columns]
        df_weak = df_weak[weak_cols]
        if "متوسط_قيمة_التداول_10" in df_weak.columns:
            df_weak = df_weak.sort_values("متوسط_قيمة_التداول_10", ascending=False)
        df_weak = df_weak.reset_index(drop=True)
    else:
        df_weak = df.head(0).copy()

    ALL_COLS = list(df_full.columns)
    df_by_sector = build_sector_sheet(df_full, ALL_COLS)
    df_by_tier = build_tier_sheet(df_full, ALL_COLS)

    with pd.ExcelWriter(EXCEL_FILE, engine="xlsxwriter") as writer:
        df_full.to_excel(writer, sheet_name="البيانات الكاملة", index=False)
        df_opp.to_excel(writer, sheet_name="فرص الشراء", index=False)
        df_weak.to_excel(writer, sheet_name="سيولة ضعيفة", index=False)
        df_warn.to_excel(writer, sheet_name="تحذير مقاومة", index=False)
        df_rr.to_excel(writer, sheet_name="أفضل R-R", index=False)
        df_pure.to_excel(writer, sheet_name="الأسهم النقية", index=False)
        df_by_sector.to_excel(writer, sheet_name="حسب القطاع", index=False)
        df_by_tier.to_excel(writer, sheet_name="حسب الفئة", index=False)

    create_charts(df, CHART_FILE)

    build_dashboard(EXCEL_FILE, df_full, CHART_FILE)
    build_history_sheet(EXCEL_FILE)
    build_guide_sheet(EXCEL_FILE)
    build_smart_alerts_sheet(EXCEL_FILE, df_full)
    build_daily_changes_sheet(EXCEL_FILE, df_full, df_prev)

    format_excel(EXCEL_FILE)

    print("✅ Excel file and History built successfully.")
