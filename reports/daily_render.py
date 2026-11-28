"""Format HTML cho Daily Sales report — chép nguyên từ notebook (cell Display báo cáo)."""
import pandas as pd

#Display báo cáo
# ============== BẢNG MÀU ==============
COLORS = {
    'title':        '#0F172A',
    'subtitle':     '#64748B',
    'section_bg1':  '#1E3A8A',
    'section_bg2':  '#2563EB',
    'sub_label':    '#334155',
    'sub_accent':   '#2563EB',
    'head_bg1':     '#0F766E',
    'head_bg2':     '#14B8A6',
    'head_text':    '#FFFFFF',
    'row_even':     '#FFFFFF',
    'row_odd':      '#F1F5F9',
    'border':       '#E2E8F0',

    'bar_bg':       '#E2E8F0',
    'bar1':         '#0D9488',
    'bar2':         '#34D399',
    'good':         '#059669',
    'bad':          '#E11D48',
    'info':         '#0284C7',
    'grand_bg1':    '#FDE68A',
    'grand_bg2':    '#FCD34D',
    'grand_text':   '#78350F',
}

# ============== HELPER FORMAT ==============
def _is_blank(v):
    if v is None:
        return True
    if isinstance(v, str):
        return v.strip() == ''
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False

def fmt_int(v):
    if _is_blank(v):
        return ''
    try:
        return f"{int(round(float(v))):,}"
    except (TypeError, ValueError):
        return str(v)

def fmt_pct(v, digits=0):
    if _is_blank(v):
        return ''
    try:
        return f"{float(v) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return str(v)

def fmt_text(v):
    if _is_blank(v):
        return ''
    return str(v)

# ============== CSS DÙNG CHUNG (chèn 1 lần) ==============
REPORT_CSS = f"""
<style>
.rpt-wrap {{
    font-family: 'Segoe UI', Arial, sans-serif;
    max-width: 1300px;
}}
.rpt-title {{
    color: {COLORS['title']};
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 0.5px;
    margin: 0 0 2px 0;
}}
.rpt-subtitle {{
    color: {COLORS['subtitle']};
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 1px;
    margin: 0 0 18px 0;
    text-transform: uppercase;
}}
.rpt-section {{
    background: linear-gradient(90deg, {COLORS['section_bg1']}, {COLORS['section_bg2']});
    color: #FFFFFF;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 10px 16px;
    border-radius: 8px;
    margin: 22px 0 14px 0;
    box-shadow: 0 2px 6px rgba(30,58,138,0.25);
}}
.rpt-sublabel {{
    color: {COLORS['sub_label']};
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: 1.2px;
    text-transform: uppercase;
    margin: 4px 0 8px 2px;
    border-left: 4px solid {COLORS['sub_accent']};
    padding-left: 8px;
}}
.rpt-table {{
    border-collapse: separate;
    border-spacing: 0;
    width: 100%;
    font-size: 13px;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 1px 3px rgba(15,23,42,0.08);
    margin-bottom: 10px;
}}
.rpt-table th {{
    background: linear-gradient(90deg, {COLORS['head_bg1']}, {COLORS['head_bg2']});
    color: {COLORS['head_text']};
    font-weight: 700;
    text-align: center;
    padding: 10px 12px;
    white-space: nowrap;
    border-right: 1px solid rgba(255,255,255,0.18);
}}
.rpt-table th:first-child {{ text-align: left; }}
.rpt-table td {{
    padding: 8px 12px;
    text-align: right;
    border-bottom: 1px solid {COLORS['border']};
    color: #1E293B;
    white-space: nowrap;
}}
.rpt-table td.txt {{ text-align: left; font-weight: 600; }}
.rpt-table tr.even td {{ background: {COLORS['row_even']}; }}
.rpt-table tr.odd td {{ background: {COLORS['row_odd']}; }}
.rpt-table tr:hover td {{ background: #EFF6FF; }}
.rpt-table tr.grand td {{
    background: linear-gradient(90deg, {COLORS['grand_bg1']}, {COLORS['grand_bg2']}) !important;
    color: {COLORS['grand_text']};
    font-weight: 800;
    border-top: 2px solid #F59E0B;
}}
.rpt-bar-cell {{ position: relative; text-align: right; }}
.rpt-bar-track {{
    position: absolute;
    left: 6px; right: 6px; top: 6px; bottom: 6px;
    background: {COLORS['bar_bg']};
    border-radius: 5px;
    z-index: 0;
}}
.rpt-bar-fill {{
    position: absolute;
    left: 6px; top: 6px; bottom: 6px;
    background: linear-gradient(90deg, rgba(13,148,136,0.30), rgba(52,211,153,0.45));
    border: 1px solid rgba(13,148,136,0.35);
    border-radius: 5px;
    z-index: 1;
}}
.rpt-bar-val {{
    position: relative;
    z-index: 2;
    font-weight: 700;
    color: #0F172A;
    padding-right: 6px;
}}
.rpt-good {{ color: {COLORS['good']}; font-weight: 700; }}
.rpt-bad {{ color: {COLORS['bad']}; font-weight: 700; }}
.rpt-info {{ color: {COLORS['info']}; font-weight: 700; }}
</style>
"""

# ============== HÀM DỰNG BẢNG HTML ==============
def build_table_html(df, col_labels, bar_col=None, target_col=None,
                      pending_col=None, pct_cols=None, int_cols=None,
                      grand_total_label='Grand Total'):
    """
    df          : DataFrame nguồn (đã có dòng Grand Total ở cuối)
    col_labels  : dict {ten_cot_trong_df: nhan_hien_thi}, theo đúng thứ tự cần hiển thị
    bar_col     : tên cột hiển thị dạng data-bar (vd 'Total_Enrolled_Debt')
    target_col  : tên cột % so target -> tô xanh nếu >=100%, đỏ nếu <100%
    pending_col : tên cột KPI pending -> tô đỏ nếu âm, xanh dương nếu dương
    pct_cols    : list cột hiển thị dạng %
    int_cols    : list cột hiển thị dạng số nguyên có dấu phẩy
    """
    pct_cols = pct_cols or []
    int_cols = int_cols or []
    cols = list(col_labels.keys())

    max_bar = 0
    if bar_col and bar_col in df.columns:
        non_total = df[df.iloc[:, 0] != grand_total_label]
        vals = pd.to_numeric(non_total[bar_col], errors='coerce').fillna(0)
        max_bar = vals.max() if len(vals) else 0

    header_html = "".join(f"<th>{label}</th>" for label in col_labels.values())

    rows_html = []
    for i, (_, row) in enumerate(df.iterrows()):
        is_grand = fmt_text(row.iloc[0]) == grand_total_label
        row_class = 'grand' if is_grand else ('even' if i % 2 == 0 else 'odd')
        cells = []
        for col in cols:
            val = row[col] if col in row else ''
            first_col = (col == cols[0])

            if bar_col and col == bar_col and not is_grand:
                num = 0.0
                try:
                    num = float(val)
                except (TypeError, ValueError):
                    num = 0.0
                pct_width = max(0.0, min(100.0, (num / max_bar * 100) if max_bar else 0))
                cells.append(
                    f'<td class="rpt-bar-cell" style="min-width:150px;">'
                    f'<div class="rpt-bar-track"></div>'
                    f'<div class="rpt-bar-fill" style="width:{pct_width:.1f}%;"></div>'
                    f'<span class="rpt-bar-val">{fmt_int(val)}</span>'
                    f'</td>'
                )
            elif bar_col and col == bar_col and is_grand:
                cells.append(f'<td>{fmt_int(val)}</td>')
            elif target_col and col == target_col:
                txt = fmt_pct(val)
                if is_grand or not txt:
                    cells.append(f'<td>{txt}</td>')
                else:
                    css = 'rpt-good' if (not _is_blank(val) and float(val) >= 1.0) else 'rpt-bad'
                    cells.append(f'<td><span class="{css}">{txt}</span></td>')
            elif pending_col and col == pending_col:
                if is_grand or _is_blank(val):
                    cells.append('<td></td>')
                else:
                    num = float(val)
                    css = 'rpt-bad' if num > 0 else 'rpt-info'
                    cells.append(f'<td><span class="{css}">{fmt_int(val)}</span></td>')
            elif col in pct_cols:
                cells.append(f'<td>{fmt_pct(val)}</td>')
            elif col in int_cols:
                cells.append(f'<td>{fmt_int(val)}</td>')
            elif first_col:
                cells.append(f'<td class="txt">{fmt_text(val)}</td>')
            else:
                cells.append(f'<td>{fmt_text(val)}</td>')
        rows_html.append(f'<tr class="{row_class}">{"".join(cells)}</tr>')

    return (
        f'<table class="rpt-table">'
        f'<thead><tr>{header_html}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        f'</table>'
    )

# ============== NHÃN CỘT CHO 2 BẢNG ==============
total_col_labels = {
    'Agent': 'Agent',
    'Position': 'Position',
    'KPI': 'KPI',
    'Total_Billable': 'Total Billable',
    'Has_Report': 'Has Report',
    'No_Report': 'No Report',
    '%_Has_Report': '% Has Report',
    'Total_Enrolled_Debt': 'Total Enrolled Debt',
    'Count_enrolled': 'Count Enrolled',
    'Average': 'Average',
    'Tỉ lệ convert': 'Tỉ Lệ Convert',
    'Tỉ lệ Target': 'Tỉ Lệ Target',
    'KPI pending': 'KPI Pending',
    'Min debt/ngay (con lai)': 'Min Debt/Ngày (còn lại)',
}

daily_col_labels = {
    'Agent': 'Agent',
    'Position': 'Position',
    'Total_Billable': 'Total Billable',
    'Has_Report': 'Has Report',
    'No_Report': 'No Report',
    'Total_Enrolled_Debt': 'Total Enrolled Debt',
    'Count_enrolled': 'Count Enrolled',
}

# ============== DỰNG HTML HOÀN CHỈNH ==============
def render_daily_html(res):
    report_date = res['report_date']
    title_html = (
        f'<div class="rpt-title">BÁO CÁO KPI THÁNG {report_date.strftime("%m.%Y")}</div>'
        f'<div class="rpt-subtitle">Tính đến ngày {report_date.strftime("%d/%m/%y")}</div>'
    )
    total_html = build_table_html(
        res['pivot_perform_agent'], total_col_labels,
        bar_col='Total_Enrolled_Debt',
        target_col='Tỉ lệ Target',
        pending_col='KPI pending',
        pct_cols=['%_Has_Report', 'Tỉ lệ convert'],
        int_cols=['KPI', 'Total_Billable', 'Has_Report', 'No_Report',
                  'Count_enrolled', 'Average', 'Min debt/ngay (con lai)'],
    )
    daily_html = (
        '<div class="rpt-section">Performance ' + res['str_date'] + ' </div>'
        + build_table_html(
            res['pivot_daily_perform_agent'], daily_col_labels,
            bar_col='Total_Enrolled_Debt',
            int_cols=['Total_Billable', 'Has_Report', 'No_Report', 'Count_enrolled'],
        )
    )
    return REPORT_CSS + '<div class="rpt-wrap">' + title_html + total_html + daily_html + '</div>'


def render_daily_blocks(res):
    """Giống render_daily_html nhưng tách 2 bảng thành 2 khối (mỗi bảng một nút chụp ảnh).

    Trả về (css, [(html, name), ...]).
    """
    report_date = res['report_date']
    full = render_daily_html(res)
    body = full[len(REPORT_CSS) + len('<div class="rpt-wrap">'):-len('</div>')]
    i = body.index('<div class="rpt-section">')
    first, second = body[:i], body[i:]
    return REPORT_CSS, [
        ('<div class="rpt-wrap">' + first + '</div>', f"KPI thang {report_date.strftime('%m.%Y')} den {report_date.strftime('%d.%m.%y')}"),
        ('<div class="rpt-wrap">' + second + '</div>', f"Performance {res['str_date']}"),
    ]


# ============== STYLER CHO FILE EXCEL (giống hệt bảng HTML ở trên) ==============
def _daily_styler(df, col_labels, caption, caption_props, bar_col=None, target_col=None, pending_col=None,
                  pct_cols=None, int_cols=None, grand_total_label='Grand Total'):
    pct_cols = pct_cols or []
    int_cols = int_cols or []
    cols = [c for c in col_labels if c in df.columns]
    data = df[cols].reset_index(drop=True)
    is_grand = data.iloc[:, 0].map(fmt_text) == grand_total_label

    def fmt_cell(col):
        if col in pct_cols or col == target_col:
            return lambda v: fmt_pct(v)
        if col in int_cols or col in (bar_col, pending_col):
            return lambda v: fmt_int(v)
        return lambda v: fmt_text(v)

    def row_css(row):
        i = row.name
        if is_grand.iloc[i]:
            base = (f"background-color:{COLORS['grand_bg1']};color:{COLORS['grand_text']};font-weight:800;"
                    "border-top:2px solid #F59E0B")
            return [base + (";text-align:left" if col == cols[0] else "") for col in row.index]
        bg = COLORS['row_even'] if i % 2 == 0 else COLORS['row_odd']
        out = []
        for col in row.index:
            css = f"background-color:{bg}"
            v = row[col]
            if col == cols[0]:
                css += ";text-align:left;font-weight:600"
            elif col == target_col and not _is_blank(v):
                css += f";color:{COLORS['good'] if float(v) >= 1.0 else COLORS['bad']};font-weight:700"
            elif col == pending_col and not _is_blank(v):
                css += f";color:{COLORS['bad'] if float(v) > 0 else COLORS['info']};font-weight:700"
            elif col == bar_col:
                css += ";font-weight:700;color:#0F172A"
            out.append(css)
        return out

    sty = data.style.hide(axis="index").format({c: fmt_cell(c) for c in cols})
    if pending_col in cols:     # dòng Grand Total: ô KPI pending để trống như trên web
        sty = sty.format(lambda v: '', subset=pd.IndexSlice[is_grand[is_grand].index, [pending_col]])
    sty = sty.apply(row_css, axis=1)
    if bar_col in cols and (~is_grand).any():
        sty = sty.bar(subset=pd.IndexSlice[is_grand[~is_grand].index, [bar_col]], color="#5FD4B5", vmin=0)
    sty = sty.relabel_index([col_labels[c] for c in cols], axis="columns")
    return sty.set_caption(caption).set_table_styles([
        {'selector': '', 'props': [('font-family', "'Segoe UI', Arial, sans-serif"), ('font-size', '13px')]},
        {'selector': 'caption', 'props': caption_props},
        {'selector': 'th', 'props': [('background', COLORS['head_bg1']), ('color', COLORS['head_text']),
                                     ('font-weight', '700'), ('text-align', 'center'),
                                     ('border-right', '1px solid #3B9A92')]},
        {'selector': 'th:nth-child(1)', 'props': [('text-align', 'left')]},
        {'selector': 'td', 'props': [('text-align', 'right'), ('color', '#1E293B'),
                                     ('border-bottom', f"1px solid {COLORS['border']}")]},
    ])


def daily_stylers(res):
    """[bảng KPI tháng, bảng Performance ngày] dạng Styler để xuất Excel giống báo cáo trên web."""
    report_date = res['report_date']
    title = f"BÁO CÁO KPI THÁNG {report_date.strftime('%m.%Y')}  ·  Tính đến ngày {report_date.strftime('%d/%m/%y')}"
    total = _daily_styler(
        res['pivot_perform_agent'], total_col_labels, title,
        [('font-size', '20px'), ('font-weight', '800'), ('color', COLORS['title']), ('text-align', 'left')],
        bar_col='Total_Enrolled_Debt', target_col='Tỉ lệ Target', pending_col='KPI pending',
        pct_cols=['%_Has_Report', 'Tỉ lệ convert'],
        int_cols=['KPI', 'Total_Billable', 'Has_Report', 'No_Report', 'Count_enrolled', 'Average',
                  'Min debt/ngay (con lai)'])
    daily = _daily_styler(
        res['pivot_daily_perform_agent'], daily_col_labels, 'PERFORMANCE ' + str(res['str_date']).upper(),
        [('font-size', '14px'), ('font-weight', '700'), ('color', '#FFFFFF'), ('text-align', 'left'),
         ('background', COLORS['section_bg1'])],
        bar_col='Total_Enrolled_Debt', int_cols=['Total_Billable', 'Has_Report', 'No_Report', 'Count_enrolled'])
    return [total, daily]
