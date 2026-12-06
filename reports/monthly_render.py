"""Format HTML & Excel cho Monthly Sales report — chép nguyên từ notebook (cell format)."""
import io

import numpy as np
import pandas as pd
import xlsxwriter
import xlsxwriter.utility
#Helper: format & style báo cáo chuyên nghiệp cho tất cả các bảng pivot (dùng chung cho HTML & Excel)

# ================== CẤU HÌNH MÀU & FORMAT ==================

SECTION_COLORS = {
    'ENROLL':             {'bar': '#1F4E78', 'header': '#2E75B6'},
    'PERFORMANCE':        {'bar': '#375623', 'header': '#548235'},
    'FIRST DRAFT CLEAR':  {'bar': '#7F4A03', 'header': '#B45F06'},
    'CANCEL':             {'bar': '#4C1F70', 'header': '#7030A0'},
}

# Màu riêng cho từng nhóm cột con (áp dụng khi header là MultiIndex) để phân biệt 2 nhóm cạnh nhau
GROUP_COLORS = {
    'First Deposit Cleared Date - Enrolled date > 60 days': '#F8C471',
    'First Deposit Cleared Date - Enrolled date < 60 days': '#A9D18E',
    '1st deposit cleared - No': '#F8C471',
    '1st deposit cleared - Yes': '#A9D18E',
}

HIGHLIGHT_COLOR = '#FFF2CC'   # nền nhẹ làm nổi bật 1 cột dữ liệu
TOTAL_COLOR = '#FFF2CC'       # nền dòng Grand Total
TOTAL_TEXT = '#C00000'
PINK_COLOR = '#F8CBAD'        # ô trống chờ nhập tỷ lệ target (giống ảnh mẫu)

# Cấu hình riêng cho từng bảng: cột cần highlight, nhóm màu header, công thức, dòng phụ thêm cuối bảng
TABLE_CONFIG = {
    'Enrolled theo Line': {
        'highlight_cols': ['Enrolled'],
    },
    'Enrolled theo Vendor (English)': {
        'highlight_cols': ['Enrolled'],
    },
    'Performance theo Agent': {
        'highlight_cols': ['Total_Enrolled_Debt'],
        'extra_rows': [
            {'label': 'Tỷ lệ đạt target về debt', 'pink_cols': ['Total_Enrolled_Debt']},
            {'label': 'Tỷ lệ đạt target về convert', 'pink_cols': ['Tỉ lệ convert']},
            {'label': 'Tỷ lệ đạt target'},
        ],
    },
    'Performance theo Vendor': {
        'highlight_cols': ['Total_Enrolled_Debt'],
        'target_formula': ('Tỉ lệ Target', 'Total_Billable', 'Target'),
        'extra_rows': [
            {'label': 'Target Line Tiếng Việt', 'is_section_label': True},
            {'label': 'Tỷ lệ đạt target số debt của Line Tiếng Việt', 'pink_cols': ['Total_Enrolled_Debt']},
            {'label': 'Tỷ lệ đạt target số billable của Line Tiếng Việt'},
        ],
    },
    'Cleared 1st payment': {
        'group_colors': GROUP_COLORS,
    },
    'Cancel theo Agent (Vietnamese)': {'group_colors': GROUP_COLORS},
    'Cancel theo Disposition (Vietnamese)': {'group_colors': GROUP_COLORS},
    'Cancel theo Vendor (English)': {'group_colors': GROUP_COLORS},
    'Cancel theo Disposition (English)': {'group_colors': GROUP_COLORS},
}


# ================== HÀM DÙNG CHUNG ==================

def col_label(col):
    if isinstance(col, tuple):
        return ' '.join(str(c) for c in col if str(c) and str(c).lower() != 'nan')
    return str(col)

def col_top(col):
    return col[0] if isinstance(col, tuple) else None

def classify_col(col, series):
    name = col_label(col).lower()
    if not pd.api.types.is_numeric_dtype(series):
        return 'text'
    if any(k in name for k in ['tỉ lệ', 'tỷ lệ', '%', 'rate']):
        return 'percent'
    if any(k in name for k in ['debt', 'sum', 'average', 'amount', 'KPI']):
        return 'currency'
    if 'count' in name:
        return 'integer'
    return 'number'

def is_total_row(row):
    #Dò 'Grand Total' trên toàn bộ dòng, vì sau khi reorder cột, nhãn có thể không còn ở cột đầu tiên
    return (row.astype(str) == 'Grand Total').any()

def is_grand_total_col(col):
    #Cột tên "Grand Total" (flat hoặc level0 của MultiIndex) -> cần in đậm toàn bộ cột
    return col == 'Grand Total' or col_top(col) == 'Grand Total'

def find_col(df, name):
    #Tìm cột theo tên (hỗ trợ cả MultiIndex lẫn flat)
    for c in df.columns:
        if col_label(c) == name or (isinstance(c, str) and c == name):
            return c
    return None

def fmt_value(val, kind):
    if pd.isna(val) or val == '':
        return ''
    if kind == 'percent':
        return f'{val:.0%}'
    if kind in ('currency', 'integer', 'number'):
        return f'{val:,.0f}'
    return str(val)


def reconcile_totals(df):
    """Làm cho dòng / cột Grand Total bằng đúng tổng các số ĐANG HIỂN THỊ.

    Báo cáo hiển thị số tiền / số lượng không có phần thập phân, còn Grand Total tính từ số lẻ
    -> cộng các dòng trên (đã làm tròn) có thể lệch Grand Total 1-2 đơn vị.
    Cách xử lý: với các cột cộng dồn (Grand Total = tổng các dòng), làm tròn từng ô về số nguyên rồi tính lại
    Grand Total = tổng các ô đã làm tròn. Cột tỉ lệ / trung bình (không cộng dồn) giữ nguyên.
    """
    df = df.copy()
    orig = df.copy()                     # kiểm tra cộng dồn trên số gốc (trước khi làm tròn)
    n = len(df)
    gt_rows = [i for i in range(n) if is_total_row(df.iloc[i])]
    if not gt_rows:
        return df
    g = gt_rows[-1]
    body = [i for i in range(n) if i not in gt_rows]
    tol = lambda k: 0.01 * max(1, k)                                     # noqa: E731
    num_cols = [j for j, c in enumerate(df.columns)
                if classify_col(c, df[c]) in ('currency', 'integer', 'number')
                and not any(k in col_label(c).lower() for k in ('average', 'avg', 'trung bình'))]
    rounded = set()
    # ---- theo cột: các dòng -> dòng Grand Total
    for j in num_cols:
        col = pd.to_numeric(df.iloc[:, j], errors='coerce')
        rows, gt = col.iloc[body], col.iloc[g]
        if pd.isna(gt) or rows.isna().all() or abs(rows.sum() - gt) > tol(len(rows)):
            continue                                                     # không phải cột cộng dồn
        r = rows.round(0)
        if df.iloc[:, j].dtype.kind in 'iu' and not r.isna().any():
            r = r.astype(df.iloc[:, j].dtype)
        df.iloc[body, j] = r.values
        df.iloc[g, j] = r.sum()
        rounded.add(j)
    # ---- theo dòng: cột Grand Total (bảng chia nhóm cột, vd Cancel) = tổng các cột cùng loại
    for j in num_cols:
        c = df.columns[j]
        if not is_grand_total_col(c) or not isinstance(c, tuple):
            continue
        sub = str(c[-1]).strip().lower()                                 # vd 'Sum' ~ 'Sum of enrolled debt'
        same = [k for k in num_cols if k != j and not is_grand_total_col(df.columns[k])
                and isinstance(df.columns[k], tuple)
                and (str(df.columns[k][-1]).strip().lower() == sub
                     or str(df.columns[k][-1]).strip().lower().startswith(sub + ' '))]
        if not same:
            continue
        for i in range(n):
            parts0 = pd.to_numeric(orig.iloc[i, same], errors='coerce')
            cur0 = pd.to_numeric(pd.Series([orig.iloc[i, j]]), errors='coerce').iloc[0]
            if pd.isna(cur0) or parts0.isna().all() or abs(parts0.sum() - cur0) > tol(len(same)):
                continue
            df.iloc[i, j] = pd.to_numeric(df.iloc[i, same], errors='coerce').round(0).sum()
    return df


# ================== RENDER HTML ==================

def build_html_table(df, title, header_bg, config=None):
    config = config or {}
    highlight_cols = set(config.get('highlight_cols', []))
    group_colors = config.get('group_colors')
    extra_rows = config.get('extra_rows', [])

    is_multi = isinstance(df.columns, pd.MultiIndex)
    ncols = len(df.columns)

    def th_bg(col):
        top = col_top(col)
        if group_colors and top in group_colors:
            return group_colors[top]
        return header_bg

    html = [f"<div style='margin-bottom:30px;'>"
            f"<div style='font-weight:bold; font-size:15px; color:{header_bg}; "
            f"font-family:Segoe UI, Arial, sans-serif; margin-bottom:4px;'>{title}</div>"]
    html.append("<table style='border-collapse:collapse; font-family:Segoe UI, Arial, sans-serif; font-size:13px;'>")

    # ---- header ----
    if is_multi:
        level0_vals = [c[0] for c in df.columns]
        html.append("<tr>")
        idx = 0
        while idx < ncols:
            val = level0_vals[idx]
            span = 1
            while idx + span < ncols and level0_vals[idx + span] == val:
                span += 1
            bg = group_colors.get(val, header_bg) if group_colors else header_bg
            disp = '' if val in ('', None) else val
            html.append(f"<th colspan='{span}' style='background:{bg}; color:white; border:1px solid #ccc; "
                        f"padding:6px 10px; text-align:center;'>{disp}</th>")
            idx += span
        html.append("</tr><tr>")
        for c in df.columns:
            bg = th_bg(c)
            html.append(f"<th style='background:{bg}; color:white; border:1px solid #ccc; "
                        f"padding:6px 10px; text-align:center;'>{c[1]}</th>")
        html.append("</tr>")
    else:
        html.append("<tr>")
        for c in df.columns:
            bg = th_bg(c)
            html.append(f"<th style='background:{bg}; color:white; border:1px solid #ccc; "
                        f"padding:6px 10px; text-align:center;'>{c}</th>")
        html.append("</tr>")

    # ---- data rows ----
    for i in range(len(df)):
        row = df.iloc[i]
        total = is_total_row(row)
        html.append("<tr>")
        for c in df.columns:
            kind = classify_col(c, df[c])
            val = fmt_value(row[c], kind)
            style = "border:1px solid #ddd; padding:5px 10px;"
            if total:
                style += f"font-weight:bold; color:{TOTAL_TEXT}; background:{TOTAL_COLOR};"
            else:
                if col_label(c) in highlight_cols:
                    style += f"background:{HIGHLIGHT_COLOR};"
                if is_grand_total_col(c):
                    style += "font-weight:bold;"
            align = "text-align:right;" if kind in ('currency', 'integer', 'number', 'percent') else "text-align:left;"
            html.append(f"<td style='{style}{align}'>{val}</td>")
        html.append("</tr>")

    # ---- extra rows (footer, vd Tỷ lệ đạt target) ----
    for extra in extra_rows:
        label = extra['label']
        pink_cols = set(extra.get('pink_cols', []))
        is_section_label = extra.get('is_section_label', False)
        html.append("<tr>")
        if is_section_label:
            html.append(f"<td colspan='{ncols}' style='border:1px solid #ddd; padding:5px 10px; "
                        f"font-style:italic; text-decoration:underline; color:#C00080; font-weight:bold;'>{label}</td>")
        else:
            html.append(f"<td style='border:1px solid #ddd; padding:5px 10px; font-style:italic; "
                        f"text-decoration:underline;'>{label}</td>")
            values = extra.get('values', {})
            for c in df.columns[1:]:
                bg = f"background:{PINK_COLOR};" if col_label(c) in pink_cols else ""
                v = values.get(col_label(c))
                if v is None:
                    html.append(f"<td style='border:1px solid #ddd; padding:5px 10px; {bg}'></td>")
                else:
                    html.append(f"<td style='border:1px solid #ddd; padding:5px 10px; {bg}text-align:right; "
                                f"font-weight:bold;'>{v:.1%}</td>")
        html.append("</tr>")

    html.append("</table></div>")
    return ''.join(html)


def render_section(section_title, tables, table_config=None):
    table_config = table_config or TABLE_CONFIG
    colors = SECTION_COLORS.get(section_title, {'bar': '#1F4E78', 'header': '#2E75B6'})
    html = (f"<h2 style='color:white; background:{colors['bar']}; padding:8px 12px; border-radius:3px; "
            f"margin-top:35px; font-family:Segoe UI, Arial, sans-serif;'>{section_title}</h2>")
    for title, df in tables:
        config = table_config.get(title, {})
        html += build_html_table(df, title, colors['header'], config)
    return html


# ================== EXPORT EXCEL ==================

def export_report_excel(report_sections, output_file=None, table_config=None):
    table_config = table_config or TABLE_CONFIG
    """output_file=None -> trả về bytes (dùng cho nút tải trên web)."""
    buf = io.BytesIO() if output_file is None else output_file
    workbook = xlsxwriter.Workbook(buf, {'in_memory': True})
    ws = workbook.add_worksheet('Report')
    ws.hide_gridlines(2)

    fmt_title = workbook.add_format({'bold': True, 'font_size': 12})
    fmt_label = workbook.add_format({'border': 1, 'italic': True, 'underline': True})
    fmt_label_section = workbook.add_format({'italic': True, 'underline': True, 'bold': True, 'font_color': '#C00080'})

    def base_props(bg):
        return {'bold': True, 'font_color': 'white', 'bg_color': bg, 'border': 1,
                'align': 'center', 'valign': 'vcenter', 'text_wrap': True}

    fmt_header_cache = {}
    def fmt_header(bg):
        if bg not in fmt_header_cache:
            fmt_header_cache[bg] = workbook.add_format(base_props(bg))
        return fmt_header_cache[bg]

    def data_fmt(kind, total=False, highlight=False, pink=False, bold=False, pct_1dp=False):
        props = {'border': 1}
        if kind == 'percent':
            props['num_format'] = '0.0%' if pct_1dp else '0%'
        elif kind in ('currency', 'integer', 'number'):
            props['num_format'] = '#,##0'
        if total:
            props.update({'bold': True, 'font_color': TOTAL_TEXT, 'bg_color': TOTAL_COLOR})
        else:
            if pink:
                props['bg_color'] = PINK_COLOR
            elif highlight:
                props['bg_color'] = HIGHLIGHT_COLOR
            if bold:
                props['bold'] = True
        return workbook.add_format(props)

    row = 1
    max_col_width = 0

    for section_title, tables in report_sections.items():
        colors = SECTION_COLORS.get(section_title, {'bar': '#1F4E78', 'header': '#2E75B6'})
        fmt_section = workbook.add_format({'bold': True, 'font_size': 14, 'font_color': 'white',
                                            'bg_color': colors['bar'], 'align': 'left', 'valign': 'vcenter'})
        max_cols_in_section = max(len(df.columns) for _, df in tables)
        ws.merge_range(row, 0, row, max(max_cols_in_section - 1, 0), section_title, fmt_section)
        row += 2

        for title, df in tables:
            config = table_config.get(title, {})
            highlight_cols = set(config.get('highlight_cols', []))
            group_colors = config.get('group_colors')
            extra_rows = config.get('extra_rows', [])
            target_formula = config.get('target_formula')

            ws.write(row, 0, title, fmt_title)
            row += 1

            is_multi = isinstance(df.columns, pd.MultiIndex)
            ncols = len(df.columns)

            def header_bg_for(col):
                top = col_top(col)
                if group_colors and top in group_colors:
                    return group_colors[top]
                return colors['header']

            if is_multi:
                level0_vals = [c[0] for c in df.columns]
                col_idx = 0
                while col_idx < ncols:
                    val = level0_vals[col_idx]
                    span = 1
                    while col_idx + span < ncols and level0_vals[col_idx + span] == val:
                        span += 1
                    bg = group_colors.get(val, colors['header']) if group_colors else colors['header']
                    if span > 1:
                        ws.merge_range(row, col_idx, row, col_idx + span - 1, val, fmt_header(bg))
                    else:
                        ws.write(row, col_idx, val, fmt_header(bg))
                    col_idx += span
                for j, c in enumerate(df.columns):
                    ws.write(row + 1, j, c[1], fmt_header(header_bg_for(c)))
                header_row_end = row + 1
            else:
                for j, c in enumerate(df.columns):
                    ws.write(row, j, c, fmt_header(header_bg_for(c)))
                header_row_end = row

            data_start = header_row_end + 1
            col_positions = {col_label(c): j for j, c in enumerate(df.columns)}

            for i in range(len(df)):
                excel_row = data_start + i
                is_total = is_total_row(df.iloc[i])
                for j, c in enumerate(df.columns):
                    label = col_label(c)
                    val = df.iloc[i, j]
                    kind = classify_col(c, df[c])
                    highlight = label in highlight_cols
                    f = data_fmt(kind, total=is_total, highlight=highlight, bold=is_grand_total_col(c))

                    # Ghi công thức Tỉ lệ Target = IFERROR(Total_Billable/Target,"") nếu được cấu hình
                    # (áp dụng cho cả dòng Grand Total, đúng theo công thức người dùng yêu cầu)
                    if target_formula and label == target_formula[0]:
                        billable_col = col_positions[target_formula[1]]
                        target_col = col_positions[target_formula[2]]
                        c1 = xlsxwriter.utility.xl_rowcol_to_cell(excel_row, billable_col)
                        c2 = xlsxwriter.utility.xl_rowcol_to_cell(excel_row, target_col)
                        ws.write_formula(excel_row, j, f'=IFERROR({c1}/{c2},"")', f)
                    else:
                        ws.write(excel_row, j, '' if pd.isna(val) else val, f)

            row = data_start + len(df)

            # ---- các dòng phụ cuối bảng (Tỷ lệ đạt target...) ----
            for extra in extra_rows:
                if extra.get('is_section_label'):
                    ws.write(row, 0, extra['label'], fmt_label_section)
                else:
                    ws.write(row, 0, extra['label'], fmt_label)
                    pink_cols = set(extra.get('pink_cols', ['KPI', ]))
                    values = extra.get('values', {})
                    for j, c in enumerate(df.columns):
                        if j == 0:
                            continue
                        label = col_label(c)
                        if values.get(label) is not None:
                            f = data_fmt('percent', pink=(label in pink_cols), bold=True, pct_1dp=True)
                            ws.write_number(row, j, float(values[label]), f)
                        else:
                            f = data_fmt('text', pink=(label in pink_cols))
                            ws.write(row, j, '', f)
                row += 1

            row += 2  # cách 2 dòng trước bảng tiếp theo
            max_col_width = max(max_col_width, ncols)
        row += 1  # cách thêm giữa các phần

    for c in range(max_col_width):
        ws.set_column(c, c, 22)

    workbook.close()
    if output_file is None:
        return buf.getvalue()


def render_full_html(report_sections, report_month, table_config=None):
    """Tương đương cell display trong notebook: tiêu đề + 4 phần."""
    full_html = (f"<h1 style='color:#1F4E78; font-family:Segoe UI, Arial, sans-serif;'>"
                 f"BÁO CÁO TỔNG HỢP THÁNG {report_month.strftime('%m.%Y')}</h1>")
    for section_title, tables in report_sections.items():
        full_html += render_section(section_title, tables, table_config)
    return full_html


def with_targets(perform_agent, target_debt=None, target_convert=None, table_config=None):
    """Điền 2 ô hồng 'Tỷ lệ đạt target về debt / convert' của bảng Performance theo Agent.

    - debt:    Total_Enrolled_Debt (Grand Total) / target_debt
    - convert: Tỉ lệ convert (Grand Total)       / target_convert   (target_convert dạng tỉ lệ, vd 0.3 = 30%)
    Trả về (table_config mới, dict kết quả).
    """
    import copy
    cfg = copy.deepcopy(table_config or TABLE_CONFIG)
    gt = perform_agent[perform_agent.astype(str).eq('Grand Total').any(axis=1)]
    actual_debt = float(pd.to_numeric(gt['Total_Enrolled_Debt'], errors='coerce').iloc[0]) if len(gt) else None
    actual_conv = float(pd.to_numeric(gt['Tỉ lệ convert'], errors='coerce').iloc[0]) if len(gt) else None
    out = {'actual_debt': actual_debt, 'actual_convert': actual_conv,
           'debt': (actual_debt / target_debt) if (target_debt and actual_debt is not None) else None,
           'convert': (actual_conv / target_convert) if (target_convert and actual_conv is not None) else None}
    for extra in cfg['Performance theo Agent']['extra_rows']:
        if extra['label'] == 'Tỷ lệ đạt target về debt' and out['debt'] is not None:
            extra['values'] = {'Total_Enrolled_Debt': out['debt']}
        if extra['label'] == 'Tỷ lệ đạt target về convert' and out['convert'] is not None:
            extra['values'] = {'Tỉ lệ convert': out['convert']}
    return cfg, out


def render_blocks(report_sections, report_month, table_config=None):
    """Giống render_full_html nhưng tách thành từng khối để mỗi bảng có nút chụp ảnh riêng.

    Trả về list (kind, html, name): kind = 'title' | 'section' | 'table'. Ghép html lại = render_full_html.
    """
    table_config = table_config or TABLE_CONFIG
    blocks = [("title", f"<h1 style='color:#1F4E78; font-family:Segoe UI, Arial, sans-serif;'>"
                        f"BÁO CÁO TỔNG HỢP THÁNG {report_month.strftime('%m.%Y')}</h1>", None)]
    for section_title, tables in report_sections.items():
        colors = SECTION_COLORS.get(section_title, {'bar': '#1F4E78', 'header': '#2E75B6'})
        blocks.append(("section", f"<h2 style='color:white; background:{colors['bar']}; padding:8px 12px; "
                                  f"border-radius:3px; margin-top:35px; font-family:Segoe UI, Arial, sans-serif;'>"
                                  f"{section_title}</h2>", None))
        for title, df in tables:
            blocks.append(("table", build_html_table(df, title, colors['header'], table_config.get(title, {})),
                           f"{title} {report_month.strftime('%m.%Y')}"))
    return blocks
