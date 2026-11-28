"""KPI Negotiator report — logic từ KPI_report_new.ipynb."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from pandas.tseries.offsets import CustomBusinessDay

from reports.sales_daily import DEFAULT_HOLIDAYS
from reports.colormap import gradient_css
from reports.compat import blank_col, fillna_blank
from reports.warnings import WarningLog

DEFAULT_EXCLUDED_NEGOTIATORS = ['TRI LING', 'VI DO Deactivated']
DEFAULT_EXCLUDED_AGENT_STATUS = ['Nghỉ']
NOT_ENROLLED = ['cancelled', 'paused', 'DraftRecovery']
DEFAULT_KPI_PHONG = 6_800_000
DEFAULT_KPI_THUTHACH_1 = 7_000_000
DEFAULT_KPI_THUTHACH_2 = 7_200_000


def business_days_remaining(today, us_bd):
    end_month = today + pd.offsets.MonthEnd(0)
    bdays = pd.date_range(start=today + pd.Timedelta(days=1), end=end_month, freq=us_bd)
    return len(bdays)


def create_summary_table(report, df_data, kpi_level, sort_by, df_agent, remain_bus_day, bus_date_to_count):
    df_data = df_agent.merge(df_data, how='outer', left_on='AGENT', right_on='Negotiator')
    df_data['Level'] = df_data['Level'].fillna('')

    df_data['OB_ENG_TEMP'] = np.where(df_data['Affiliate'] == True, df_data['Original Balance'], 0)   # noqa: E712
    df_data['OB_VIE_TEMP'] = np.where(df_data['Affiliate'] == False, df_data['Original Balance'], 0)  # noqa: E712

    df_summary = df_data.groupby(['AGENT', 'Level', kpi_level], dropna=False).agg(
        TOTAL_OB=('Original Balance', 'sum'),
        OB_ENG=('OB_ENG_TEMP', 'sum'),
        OB_VIE=('OB_VIE_TEMP', 'sum'),
        TOTAL_ACCOUNT=('Profile Id', 'count'),
    ).reset_index()

    df_summary['% ACHIEVEMENT'] = np.where(df_summary[kpi_level] > 0, df_summary['TOTAL_OB'] / df_summary[kpi_level], '')
    df_summary['Avg OB'] = np.where(df_summary['TOTAL_ACCOUNT'] > 0, df_summary['TOTAL_OB'] / df_summary['TOTAL_ACCOUNT'], '')
    df_summary['KPI PENDING'] = df_summary[kpi_level] - df_summary['TOTAL_OB']
    with np.errstate(divide='ignore', invalid='ignore'):
        df_summary['MIN OB/NGAY (CON LAI)'] = np.where((remain_bus_day > 0) & (df_summary['KPI PENDING'] > 0),
                                                       df_summary['KPI PENDING'] / bus_date_to_count, 0)

    df_summary = (df_summary.sort_values(by=['Level'], ascending=True).sort_values(by=sort_by, ascending=False)
                  .reset_index(drop=True))

    # Remove 'JAKE TON' if TOTAL_OB is 0
    if 'AGENT' in df_summary.columns and 'TOTAL_OB' in df_summary.columns:
        jake_ton_ob_row = df_summary.loc[df_summary['AGENT'] == 'JAKE TON']
        if not jake_ton_ob_row.empty and jake_ton_ob_row['TOTAL_OB'].iloc[0] == 0:
            df_summary = df_summary[df_summary['AGENT'] != 'JAKE TON'].reset_index(drop=True)

    grand_total_OB = df_summary['TOTAL_OB'].sum()
    grand_total_account = df_summary['TOTAL_ACCOUNT'].sum()
    grand_total = pd.DataFrame({
        'AGENT': ['Grand Total'], 'Level': [''], '% ACHIEVEMENT': [''],
        'TOTAL_OB': [grand_total_OB], 'OB_ENG': [df_summary['OB_ENG'].sum()], 'OB_VIE': [df_summary['OB_VIE'].sum()],
        'TOTAL_ACCOUNT': [grand_total_account],
    })
    grand_total.loc[0, 'Avg OB'] = grand_total_OB / grand_total_account if grand_total_account > 0 else ''
    grand_total.loc[0, 'KPI PENDING'] = ''
    grand_total.loc[0, 'MIN OB/NGAY (CON LAI)'] = df_summary['MIN OB/NGAY (CON LAI)'].sum()

    rank_col_name = f'RANKING {report.upper()}'
    df_summary[rank_col_name] = blank_col(df_summary.index)
    non_total_rows = df_summary['AGENT'] != 'Grand Total'
    df_summary.loc[non_total_rows, rank_col_name] = (df_summary.loc[non_total_rows, 'TOTAL_OB']
                                                     .rank(ascending=False, method='min').astype(int))

    df_summary = pd.concat([df_summary, grand_total]).reset_index(drop=True)
    df_summary = fillna_blank(df_summary)
    return df_summary


def run(df_data: pd.DataFrame, df_agent: pd.DataFrame, today: date | None = None, holidays=DEFAULT_HOLIDAYS,
        excluded_negotiators=DEFAULT_EXCLUDED_NEGOTIATORS, excluded_agent_status=DEFAULT_EXCLUDED_AGENT_STATUS,
        kpi_phong=DEFAULT_KPI_PHONG, kpi_thuthach_1=DEFAULT_KPI_THUTHACH_1) -> dict:
    """today: ngày tính đến (notebook: hôm qua = date.today() - 1)."""
    warn = WarningLog()
    for c in ['Negotiator', 'Profile Status', 'Original Balance', 'Affiliate', 'Profile Id', 'Liability Id',
              'Settlement Payment Created Date']:
        if c not in df_data.columns:
            warn.add(f"File export thiếu cột '{c}'", level="error")
    for c in ['AGENT', 'Level', 'Status', 'KPI THỬ THÁCH', 'KPI MIN']:
        if c not in df_agent.columns:
            warn.add(f"File NEGO AGENT thiếu cột '{c}'", level="error")
    if len(warn):
        return {'ok': False, 'warnings': warn}

    today = today or (date.today() + pd.Timedelta(days=-1))
    if isinstance(today, (pd.Timestamp, datetime)):
        today = today.date()

    df_agent = df_agent[~df_agent['Status'].isin(list(excluded_agent_status))]
    df_data = df_data[~df_data['Negotiator'].isin(list(excluded_negotiators))]

    unknown_nego = sorted(set(df_data['Negotiator'].dropna()) - set(df_agent['AGENT'].dropna()))
    if unknown_nego:
        cnt = df_data[df_data['Negotiator'].isin(unknown_nego)].groupby('Negotiator')['Original Balance'] \
            .agg(['count', 'sum']).reset_index().rename(columns={'count': 'Số account', 'sum': 'Original Balance'})
        warn.add(f"{len(unknown_nego)} Negotiator không có trong NEGO AGENT (hoặc đã nghỉ)",
                 "Vẫn được tính vào báo cáo nhưng không có Level / KPI.", data=cnt)

    us_holidays = [date.fromisoformat(str(h).strip()) for h in holidays if str(h).strip()]
    us_bd = CustomBusinessDay(holidays=us_holidays)
    remain_bus_day = business_days_remaining(today, us_bd)
    bus_date_to_count = (remain_bus_day - 2) if remain_bus_day > 2 else remain_bus_day

    df_dataKPI = df_data[~df_data['Profile Status'].isin(NOT_ENROLLED)].copy()
    df_not_countKPI = df_data[df_data['Profile Status'].isin(NOT_ENROLLED)].copy()
    total_notcount = df_not_countKPI['Original Balance'].sum()
    df_not_countKPI.loc['Total', 'Original Balance'] = total_notcount
    df_not_countKPI.loc['Total', 'Liability Id'] = "Grand Total"
    df_not_countKPI = fillna_blank(df_not_countKPI.astype(object))

    # Ngày daily: lùi về ngày làm việc gần nhất
    report_date = today
    while report_date.weekday() >= 5 or report_date in us_holidays:
        report_date -= timedelta(days=1)

    df_dataKPI['Settlement Payment Created Date'] = pd.to_datetime(
        df_dataKPI['Settlement Payment Created Date'], errors='coerce').astype('datetime64[ns]')
    df_daily_pf = df_dataKPI[df_dataKPI['Settlement Payment Created Date'].dt.date == report_date]

    args = dict(df_agent=df_agent, remain_bus_day=remain_bus_day, bus_date_to_count=bus_date_to_count)
    df_monthly_summary = create_summary_table('monthly', df_dataKPI, 'KPI THỬ THÁCH', 'TOTAL_OB', **args)
    df_daily_summary = create_summary_table('daily', df_daily_pf, 'KPI THỬ THÁCH', 'TOTAL_OB', **args)
    df_monthly_summary.rename(columns={'% ACHIEVEMENT': '%KPI THỬ THÁCH'}, inplace=True)
    df_daily_summary.rename(columns={'% ACHIEVEMENT': '%KPI MIN'}, inplace=True)

    df_monthly_summary = df_monthly_summary[['AGENT', 'Level', 'KPI THỬ THÁCH', '%KPI THỬ THÁCH', 'TOTAL_OB', 'OB_ENG',
                                             'OB_VIE', 'TOTAL_ACCOUNT', 'Avg OB', 'RANKING MONTHLY', 'KPI PENDING',
                                             'MIN OB/NGAY (CON LAI)']]
    df_daily_summary = df_daily_summary[['AGENT', 'TOTAL_OB', 'OB_ENG', 'OB_VIE', 'TOTAL_ACCOUNT', 'RANKING DAILY']]

    df_minKPI_summary = create_summary_table('monthly', df_dataKPI, 'KPI MIN', '% ACHIEVEMENT', **args)

    # KPI phòng
    grand_total_OB = df_monthly_summary.loc[len(df_monthly_summary) - 1, 'TOTAL_OB']
    kpi_box = {
        'KPI_phong': kpi_phong,
        'tile_dat_KPI': grand_total_OB / kpi_phong * 100 if kpi_phong else 0,
        'KPI_pending': kpi_phong - grand_total_OB,
        'tile_KPI_pending': (kpi_phong - grand_total_OB) / kpi_phong * 100 if kpi_phong else 0,
        'KPI_thuthach_1': kpi_thuthach_1,
        'tile_dat_KPI_thuthach_1': grand_total_OB / kpi_thuthach_1 * 100 if kpi_thuthach_1 else 0,
        'grand_total_OB': grand_total_OB,
    }

    # Daily OB matrix
    df_dataKPI['Settlement Date'] = pd.to_datetime(df_dataKPI['Settlement Payment Created Date'], errors='coerce').dt.date
    df_ob_by_date = df_dataKPI.groupby(['Settlement Date', 'Negotiator'])['Original Balance'].sum().reset_index()
    df_ob_by_date = df_ob_by_date.merge(df_agent[['AGENT', 'Level']], left_on='Negotiator', right_on='AGENT', how='left')
    df_ob_by_date.drop('AGENT', axis=1, inplace=True)
    df_ob_by_date = df_ob_by_date.rename(columns={'Settlement Date': 'DATE', 'Negotiator': 'AGENT',
                                                  'Original Balance': 'TOTAL_OB'})
    df_ob_matrix = df_ob_by_date.pivot_table(index=['AGENT', 'Level'], columns='DATE', values='TOTAL_OB').fillna(0)
    df_ob_matrix = df_ob_matrix.reset_index()
    df_ob_matrix.columns.name = None
    total_row_values = df_ob_matrix.drop(columns=['AGENT', 'Level'], errors='ignore').sum()
    grand_total_df = pd.DataFrame([['Grand Total', ''] + total_row_values.tolist()], columns=df_ob_matrix.columns)
    df_ob_matrix_with_total = pd.concat([df_ob_matrix, grand_total_df], ignore_index=True)

    return {
        'ok': True,
        'warnings': warn,
        'today': today,
        'report_date': report_date,
        'remain_bus_day': remain_bus_day,
        'bus_date_to_count': bus_date_to_count,
        'monthly': df_monthly_summary,
        'daily': df_daily_summary,
        'minkpi': df_minKPI_summary,
        'not_count': df_not_countKPI,
        'ob_matrix': df_ob_matrix_with_total,
        'kpi_box': kpi_box,
        'data_kpi': df_dataKPI,
    }


# ===================== FORMAT (chép từ notebook) =====================
PURPLE = '#7030A0'
YELLOW_FILL = '#FFD966'
GREEN_FILL = '#C6E0B4'
RED_FILL = '#FFC7CE'
RED_TEXT = '#FF0000'
BAR_COLOR = '#C9A0DC'


def _money_fmt(v):
    if (isinstance(v, str) and v == '') or v is None:
        return ''
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return '-' if v == 0 else f'{v:,.2f}'


def _int_fmt(v):
    if (isinstance(v, str) and v == '') or v is None:
        return ''
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f'{v:,.0f}'


def _pct_fmt(v):
    if (isinstance(v, str) and v == '') or v is None:
        return ''
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f'{v:.2%}'


def _pct_kpi_style(col, is_total):
    vals = pd.to_numeric(col, errors='coerce')
    valid = vals[~is_total].dropna()
    bottom5 = valid.nsmallest(min(5, len(valid))).index
    styles = []
    for idx, v in vals.items():
        if is_total.loc[idx] or pd.isna(v):
            styles.append('')
        elif v >= 1.0:
            styles.append(f'background-color: {YELLOW_FILL}')
        elif idx in bottom5 or v == 0:
            styles.append(f'background-color: {RED_FILL}; color: {RED_TEXT}')
        elif v > 0.8:
            styles.append(f'background-color: {GREEN_FILL}')
        else:
            styles.append('')
    return styles


def _pending_style(col, is_total):
    vals = pd.to_numeric(col, errors='coerce')
    valid = vals[~is_total].dropna()
    top5 = valid.nlargest(min(5, len(valid))).index
    styles = []
    for idx, v in vals.items():
        if is_total.loc[idx] or pd.isna(v):
            styles.append('')
        elif v <= 0:
            styles.append(f'background-color: {GREEN_FILL}')
        elif idx in top5:
            styles.append(f'background-color: {RED_FILL}; color: {RED_TEXT}')
        else:
            styles.append('')
    return styles


BASE_STYLES = [
    {'selector': 'th', 'props': [('background-color', PURPLE), ('color', 'white'), ('font-weight', 'bold'),
                                 ('text-align', 'center'), ('border', '1px solid #999'), ('padding', '6px')]},
    {'selector': 'td', 'props': [('border', '1px solid #ddd'), ('padding', '5px'), ('text-align', 'center')]},
    {'selector': 'caption', 'props': [('font-weight', 'bold'), ('font-size', '22px'), ('caption-side', 'top'),
                                      ('padding', '8px')]},
    {'selector': '', 'props': [('border-collapse', 'collapse'), ('font-family', "'Segoe UI', Arial, sans-serif"),
                               ('font-size', '13px')]},
]


def style_summary_table(df, ob_col=None, pct_cols=None, pending_cols=None, money_cols=None, int_cols=None,
                        ranking_cols=None, total_label='Grand Total', caption=None):
    df = df.reset_index(drop=True).copy()
    pct_cols = pct_cols or []
    pending_cols = pending_cols or []
    money_cols = money_cols or []
    int_cols = int_cols or []
    ranking_cols = ranking_cols or []
    is_total = df.iloc[:, 0].astype(str) == total_label
    sty = df.style
    fmt = {}
    for c in money_cols:
        if c in df.columns:
            fmt[c] = _money_fmt
    for c in int_cols:
        if c in df.columns:
            fmt[c] = _int_fmt
    for c in pct_cols:
        if c in df.columns:
            fmt[c] = _pct_fmt
    sty = sty.format(fmt)
    sty = sty.set_table_styles(BASE_STYLES, overwrite=False)
    if caption:
        sty = sty.set_caption(caption)
    for c in pct_cols:
        if c in df.columns:
            sty = sty.apply(lambda col: _pct_kpi_style(col, is_total), subset=[c])
    for c in pending_cols:
        if c in df.columns:
            sty = sty.apply(lambda col: _pending_style(col, is_total), subset=[c])
    for c in ranking_cols:
        if c in df.columns:
            idx = df.index[(~is_total) & (df['AGENT'] != 'JAKE TON')]
            numeric_ranks = pd.to_numeric(df.loc[idx, c], errors='coerce').dropna()
            if not numeric_ranks.empty:
                # giống background_gradient(cmap='RdYlGn_r') của notebook nhưng không cần matplotlib
                lo, hi = numeric_ranks.min(), numeric_ranks.max()
                sty = sty.apply(lambda col, lo=lo, hi=hi: gradient_css(col, 'RdYlGn_r', lo, hi),
                                subset=pd.IndexSlice[idx, c])
    if ob_col and ob_col in df.columns:
        non_total_rows = df.index[~is_total]
        if len(non_total_rows) > 0:
            values_to_bar = pd.to_numeric(df.loc[non_total_rows, ob_col], errors='coerce').dropna()
            if not values_to_bar.empty and (values_to_bar.max() - values_to_bar.min()) != 0:
                sty = sty.bar(subset=pd.IndexSlice[non_total_rows, ob_col], color=BAR_COLOR, vmin=0)

    def _highlight_total(row):
        if str(row.iloc[0]) == total_label:
            return [f'background-color: {PURPLE}; color: white; font-weight: bold'] * len(row)
        return [''] * len(row)
    return sty.apply(_highlight_total, axis=1)


def style_daily_pivot_table_refined(df_styled, total_label='Grand Total', caption=None):
    sty = df_styled.style
    sty = sty.set_table_styles(BASE_STYLES + [
        {'selector': 'td:nth-child(1)', 'props': [('background-color', '#E6E6FA'), ('font-weight', 'bold')]},
        {'selector': 'td:nth-child(2)', 'props': [('background-color', '#E6E6FA'), ('font-weight', 'bold')]},
    ], overwrite=False)
    if caption:
        sty = sty.set_caption(caption)
    numeric_cols = df_styled.select_dtypes(include=np.number).columns

    def _highlight_zeros(val):
        if isinstance(val, (int, float)) and abs(val) < 1e-6:
            return f'background-color: {RED_FILL}; color: {RED_TEXT}'
        return ''
    non_total_rows_index = df_styled[df_styled['AGENT'] != total_label].index
    for col in numeric_cols:
        sty = sty.map(_highlight_zeros, subset=pd.IndexSlice[non_total_rows_index, col])
    sty = sty.format({c: _money_fmt for c in numeric_cols})

    def _highlight_total_pivot(row):
        if str(row.iloc[0]) == total_label:
            return [f'background-color: {PURPLE}; color: white; font-weight: bold'] * len(row)
        return [''] * len(row)
    return sty.apply(_highlight_total_pivot, axis=1)


def styled_tables(res):
    today = res['today']
    money = ['KPI THỬ THÁCH', 'TOTAL_OB', 'Avg OB', 'KPI PENDING', 'MIN OB/NGAY (CON LAI)', 'OB_ENG', 'OB_VIE']
    style_monthly = style_summary_table(
        res['monthly'], ob_col='TOTAL_OB', pct_cols=['%KPI THỬ THÁCH'],
        pending_cols=['KPI PENDING', 'MIN OB/NGAY (CON LAI)'], money_cols=money,
        int_cols=['TOTAL_ACCOUNT', 'RANKING MONTHLY'], ranking_cols=['RANKING MONTHLY'],
        caption=f'UPDATE THỰC ĐẠT KPI ĐẾN {today.strftime("%m-%d-%Y")}')
    style_daily = style_summary_table(
        res['daily'], ob_col='TOTAL_OB', pct_cols=['%KPI MIN'], pending_cols=['KPI PENDING', 'MIN OB/NGAY (CON LAI)'],
        money_cols=money, int_cols=['TOTAL_ACCOUNT', 'RANKING DAILY'], ranking_cols=['RANKING DAILY'],
        caption=f'DAILY PERFORMANCE {today.strftime("%m-%d-%Y")}')
    style_minkpi = style_summary_table(
        res['minkpi'], ob_col='TOTAL_OB', pct_cols=['% ACHIEVEMENT'], pending_cols=['KPI PENDING', 'MIN OB/NGAY (CON LAI)'],
        money_cols=['KPI MIN', 'TOTAL_OB', 'Avg OB', 'KPI PENDING', 'MIN OB/NGAY (CON LAI)', 'OB_ENG', 'OB_VIE'],
        int_cols=['TOTAL_ACCOUNT', 'RANKING'],
        caption=f'THỰC ĐẠT TÍNH THEO KPI MIN TÍNH ĐẾN {today.strftime("%m-%d-%Y")}')
    style_matrix = style_daily_pivot_table_refined(
        res['ob_matrix'], caption=f'DAILY OB MATRIX TÍNH ĐẾN {today.strftime("%m-%d-%Y")}')
    style_notcount = (res['not_count'][['Liability Id', 'Profile Status', 'Negotiator', 'Original Balance']]
                      .style.format({'Original Balance': _money_fmt}).set_table_styles(BASE_STYLES[:2] + BASE_STYLES[3:],
                                                                                       overwrite=False))
    return {k: v.hide(axis='index') for k, v in dict(monthly=style_monthly, daily=style_daily, minkpi=style_minkpi,
                                                      matrix=style_matrix, notcount=style_notcount).items()}


def kpi_box_html(res) -> str:
    b = res['kpi_box']
    month = (pd.Timestamp(res['today']) + pd.Timedelta(days=1)).strftime("%m-%Y")  # notebook: datetime.now()
    rows = [
        (f"KPI tháng {month}", f"{b['KPI_phong']:,.0f}"),
        ("% ĐẠT KPI:", f"{b['tile_dat_KPI']:.2f}%"),
        ("KPI PENDING", f"{b['KPI_pending']:,.0f}"),
        ("% KPI PENDING:", f"{b['tile_KPI_pending']:.2f}%"),
        ("KPI thử thách 1", f"{b['KPI_thuthach_1']:,.0f}"),
        ("% ĐẠT KPI thử thách:", f"{b['tile_dat_KPI_thuthach_1']:.2f}%"),
    ]
    trs = "".join(f"<tr><td>{a}</td><td>{v}</td></tr>" for a, v in rows)
    return f"""
    <style>
      .custom-kpi-table {{ border-collapse: collapse; width: 40%; }}
      .custom-kpi-table td {{ border: 1px solid #999; padding: 10px; }}
      .custom-kpi-table tbody tr td:first-child {{ background-color: #E6E6FA; font-weight: bold; }}
    </style>
    <table class="custom-kpi-table" style="font-weight: bold; text-align: left; border: 1px solid #999;">
      <tbody>{trs}</tbody>
    </table>"""


def kpi_box_styler(res):
    """Ô '% KPI tháng — đạt & pending' dạng Styler (dùng cho file Excel, giống kpi_box_html)."""
    b = res['kpi_box']
    month = (pd.Timestamp(res['today']) + pd.Timedelta(days=1)).strftime("%m-%Y")
    df = pd.DataFrame({
        "Chỉ tiêu": [f"KPI tháng {month}", "% ĐẠT KPI:", "KPI PENDING", "% KPI PENDING:",
                     "KPI thử thách 1", "% ĐẠT KPI thử thách:"],
        "Giá trị": [b['KPI_phong'], b['tile_dat_KPI'], b['KPI_pending'], b['tile_KPI_pending'],
                    b['KPI_thuthach_1'], b['tile_dat_KPI_thuthach_1']],
    })
    pct_rows = [1, 3, 5]
    fmt = lambda v, i: f"{v:.2f}%" if i in pct_rows else f"{v:,.0f}"
    sty = df.style.hide(axis="index").hide(axis="columns")
    sty = sty.format(lambda v: v, subset=["Chỉ tiêu"])
    for i in range(len(df)):
        sty = sty.format(lambda v, i=i: fmt(v, i), subset=pd.IndexSlice[[i], ["Giá trị"]])
    return sty.set_table_styles([
        {'selector': 'td', 'props': [('border', '1px solid #999'), ('font-weight', 'bold'), ('text-align', 'left'),
                                     ('font-size', '15px')]},
        {'selector': 'td:nth-child(1)', 'props': [('background-color', '#E6E6FA')]},
    ])
