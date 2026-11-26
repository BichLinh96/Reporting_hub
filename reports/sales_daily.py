"""Daily Sales report — logic từ Daily_Sales_report_formatted.ipynb."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from pandas.tseries.offsets import CustomBusinessDay

from reports.sales_common import (
    clean_enrolled_debt, convert_date_col, create_pivot_billable, create_pivot_enroll_enrolled, find_duplicates,
    load_ref, rename_columns, sort_keep_grandtotal,
)
from reports.compat import to_str
from reports.warnings import WarningLog

COL_TO_GET = ['ProfileID', 'ClientName', 'Campaign', 'HasReport', 'BillingStatus', 'BillingDate',
              'ProfileStatus', 'EnrolledDate', 'EnrolledDebt', 'SalesAssignee', 'FirstDepositClearedDate',
              'PausedDate', 'CancellationDate', 'DraftRecoveryDate', 'Vendor', 'CancelDisposition',
              'FrontendCompany']

INPUTS = {
    'enroll': 'Enroll (hôm nay)',
    'billable': 'Billable (hôm nay)',
    'last_enroll': 'Enroll (ngày trước)',
    'last_billable': 'Billable (ngày trước)',
}

DEFAULT_HOLIDAYS = [
    "2026-01-01",  # New Year's Day
    "2026-01-19",  # Martin Luther King Jr. Day
    "2026-02-16",  # Washington's Birthday (Presidents Day)
    "2026-05-25",  # Memorial Day
    "2026-06-19",  # Juneteenth
    "2026-07-03",  # Independence Day (observed)
    "2026-09-07",  # Labor Day
    "2026-10-12",  # Columbus Day
    "2026-11-11",  # Veterans Day
    "2026-11-26",  # Thanksgiving Day
    "2026-12-25",  # Christmas Day
]
DEFAULT_VIE_COMPANY = ['IMPRESSIONS DEBT SERVICES - SALES', 'IMPRESSIONS DEBT SERVICES']
DEFAULT_EXCLUDED_AGENTS = ['TRI LING']


def business_days_remaining(report_date, us_bd):
    end_month = report_date + pd.offsets.MonthEnd(0)
    bdays = pd.date_range(start=report_date + pd.Timedelta(days=1), end=end_month, freq=us_bd)
    return len(bdays)


def create_perform_report(df1, df2, group_col, sort_col, remain_bus_day, bus_date_to_count):
    pivot_perform = df1.merge(df2, on=group_col, how='outer')
    pivot_perform.fillna(0, inplace=True)
    pivot_perform = sort_keep_grandtotal(pivot_perform, sort_by=sort_col, total_label='Grand Total', type=False)
    pivot_perform['Tỉ lệ convert'] = (pivot_perform['Count_enrolled']
                                      .div(pivot_perform['Total_Billable'].replace(0, np.nan)).fillna(0))
    pivot_perform['KPI'] = pd.to_numeric(pivot_perform['KPI'], errors='coerce')
    pivot_perform['Tỉ lệ Target'] = (pivot_perform['Total_Enrolled_Debt']
                                     .div(pivot_perform['KPI'].replace(0, np.nan)).fillna(0))
    pivot_perform['KPI pending'] = pivot_perform['KPI'] - pivot_perform['Total_Enrolled_Debt']
    with np.errstate(divide='ignore', invalid='ignore'):
        pivot_perform['Min debt/ngay (con lai)'] = np.where(
            (remain_bus_day > 0) & (pivot_perform['KPI pending'] > 0),
            pivot_perform['KPI pending'] / bus_date_to_count, 0)
    grand_total_mask = (pivot_perform.iloc[:, 0] == 'Grand Total')
    pivot_perform.loc[grand_total_mask, 'Min debt/ngay (con lai)'] = np.nan
    return pivot_perform


def create_daily_perform_report(df1, df2, group_col, sort_col):
    pivot_daily_perform = df1.merge(df2, on=group_col, how='outer')
    pivot_daily_perform.fillna(0, inplace=True)
    pivot_daily_perform = sort_keep_grandtotal(pivot_daily_perform, sort_by=sort_col, total_label='Grand Total', type=False)
    return pivot_daily_perform


def run(raw: dict[str, pd.DataFrame | None], ref_line, ref_agent, run_date: pd.Timestamp,
        holidays=DEFAULT_HOLIDAYS, vie_company=DEFAULT_VIE_COMPANY, excluded_agents=DEFAULT_EXCLUDED_AGENTS,
        sort_out_enroll=(), sort_out_billable=()) -> dict:
    """run_date: ngày chạy báo cáo (notebook dùng hôm nay). report_date = run_date - 1 ngày."""
    warn = WarningLog()
    run_date = pd.Timestamp(run_date).normalize()

    # ---- Load ----
    raw = dict(raw)
    if raw.get('last_billable') is None and raw.get('last_enroll') is not None:
        # notebook gốc đang đọc 'enroll <ngày trước>' cho cả last_billable
        raw['last_billable'] = raw['last_enroll']
        warn.add("Không có file 'Billable (ngày trước)'",
                 "Dùng file 'Enroll (ngày trước)' thay thế — giống cách notebook gốc đang đọc.", level="info")
    dataset = {}
    for key in INPUTS:
        if raw.get(key) is None:
            warn.add(f"Chưa có file '{INPUTS[key]}'", f"Dùng bảng rỗng cho '{key}'.", level="info")
            dataset[key] = pd.DataFrame(columns=COL_TO_GET)
        else:
            dataset[key] = raw[key]
    df_line, df_agent = load_ref(ref_line, ref_agent)

    # ---- Business days ----
    report_date = run_date - pd.Timedelta(days=1)
    us_holidays = [date.fromisoformat(str(h).strip()) for h in holidays if str(h).strip()]
    us_bd = CustomBusinessDay(holidays=us_holidays)
    remain_bus_day = business_days_remaining(report_date, us_bd)
    bus_date_to_count = (remain_bus_day - 2) if remain_bus_day > 2 else remain_bus_day

    # ---- Rename + check dup ----
    for key in dataset:
        dataset[key] = rename_columns(dataset[key])
        dup = find_duplicates(dataset[key], 'ProfileID')
        if len(dup):
            warn.add(f"[{INPUTS[key]}] Có {dup.shape[0]} dữ liệu trùng ProfileID", data=dup,
                     export_name=f"duplicate_{key}")

    new_dataset = {
        'df_enroll': dataset['enroll'].reindex(columns=COL_TO_GET),
        'df_billable': dataset['billable'].reindex(columns=COL_TO_GET),
        'df_lst_enroll': dataset['last_enroll'].reindex(columns=COL_TO_GET),
        'df_lst_billable': dataset['last_billable'].reindex(columns=COL_TO_GET),
    }

    for df in new_dataset.values():
        convert_date_col(df, normalize=True)
        df['ProfileStatus'] = to_str(df['ProfileStatus']).str.title()
        df['ProfileID'] = to_str(df['ProfileID'])
        clean_enrolled_debt(df)

    # ---- LINE theo Frontend Company ----
    agent_list = set(df_agent['Agent'])
    for key, df in new_dataset.items():
        df['Line'] = np.where(df['FrontendCompany'].isin(list(vie_company)), 'Vietnamese', 'English')

    # ---- Kiểm tra vendor mới / unknown line ----
    vendor_list = set(df_line['Vendor'])
    for key, df in new_dataset.items():
        label = key.replace('df_', '')
        new_vendor = df.loc[~df['Vendor'].isin(vendor_list), 'Vendor']
        if new_vendor.shape[0] > 0:
            warn.add(f"[{label}] New vendor: {new_vendor.nunique()} vendor ({new_vendor.shape[0]} dòng)",
                     data=new_vendor.value_counts(dropna=False).rename_axis('Vendor').reset_index(name='Số dòng'))
        mask = df['Line'].eq('Unknown')
        df.loc[mask & (df['SalesAssignee'].isin(agent_list)), 'Line'] = 'Vietnamese'
        unknown = df.loc[mask & (~df['SalesAssignee'].isin(agent_list)), 'Vendor']
        if unknown.shape[0] > 0:
            warn.add(f"[{label}] Vendor unknown line: {unknown.shape[0]} dòng",
                     data=unknown.value_counts().rename_axis('Vendor').reset_index(name='Số dòng'))

    df_enroll = new_dataset['df_enroll']
    df_billable = new_dataset['df_billable']
    df_lst_enroll = new_dataset['df_lst_enroll']
    df_lst_billable = new_dataset['df_lst_billable']

    # ---- Lọc ----
    sort_out_enroll = [str(x).strip() for x in sort_out_enroll if str(x).strip()]
    sort_out_billable = [str(x).strip() for x in sort_out_billable if str(x).strip()]
    excluded_agents = list(excluded_agents)

    df_enroll = df_enroll[~df_enroll['ProfileID'].isin(sort_out_enroll)]
    df_enroll = df_enroll[~df_enroll['SalesAssignee'].isin(excluded_agents)]

    df_billable = df_billable[~df_billable['ProfileID'].isin(sort_out_billable)]
    df_billable = df_billable[(df_billable['Line'] == 'Vietnamese') & (df_billable['BillingStatus'] == 'BILLABLE')]
    df_billable = df_billable[~df_billable['SalesAssignee'].isin(excluded_agents)]

    # ---- PIVOT ----
    a, l = df_agent, df_line
    df_enroll_Vie = df_enroll[df_enroll['Line'] == 'Vietnamese']
    pivot_enroll_enrolled_line = create_pivot_enroll_enrolled(df_enroll, 'Line', 'Total_Enrolled_Debt', 'Count', 'Average', a, l)
    pivot_enroll_enrolled_Vie_agent = create_pivot_enroll_enrolled(df_enroll_Vie, 'SalesAssignee', 'Total_Enrolled_Debt', 'Count_enrolled', 'Average', a, l)

    df_billable_Vie = df_billable[df_billable['Line'] == 'Vietnamese']
    pivot_billable_agent = create_pivot_billable(df_billable_Vie, 'SalesAssignee', a, l)

    pivot_perform_agent = create_perform_report(pivot_billable_agent, pivot_enroll_enrolled_Vie_agent,
                                                ['Agent', 'Position', 'KPI'], 'Total_Enrolled_Debt',
                                                remain_bus_day, bus_date_to_count)

    # ---- DAILY: từ ngày làm việc gần nhất ----
    daily_start = run_date - 1 * us_bd
    df_billable_daily = df_billable_Vie[df_billable_Vie['BillingDate'] >= daily_start.normalize()]
    df_enroll_Vie_daily = df_enroll_Vie[df_enroll_Vie['EnrolledDate'] >= daily_start.normalize()]

    # Check với data ngày hôm trước
    df_billable_daily = df_billable_daily[~df_billable_daily['ProfileID'].isin(df_lst_billable['ProfileID'])]
    df_enroll_Vie_daily = df_enroll_Vie_daily[~df_enroll_Vie_daily['ProfileID'].isin(df_lst_enroll['ProfileID'])]

    pivot_enrolled_Vie_agent_daily = create_pivot_enroll_enrolled(df_enroll_Vie_daily, 'SalesAssignee', 'Total_Enrolled_Debt', 'Count_enrolled', 'Average', a, l)
    pivot_billable_daily = create_pivot_billable(df_billable_daily, 'SalesAssignee', a, l)
    pivot_daily_perform_agent = create_daily_perform_report(pivot_billable_daily, pivot_enrolled_Vie_agent_daily,
                                                            ['Agent', 'Position', 'KPI'], 'Total_Enrolled_Debt')
    pivot_daily_perform_agent = pivot_daily_perform_agent[
        ['Agent', 'Position', 'Total_Billable', 'Has_Report', 'No_Report', 'Total_Enrolled_Debt', 'Count_enrolled']]

    if daily_start.normalize() != report_date.normalize():
        str_date = daily_start.strftime("%d/%m/%y") + ' - ' + report_date.strftime("%d/%m/%y")
    else:
        str_date = report_date.strftime("%d/%m/%y")

    return {
        'pivot_perform_agent': pivot_perform_agent,
        'pivot_daily_perform_agent': pivot_daily_perform_agent,
        'pivot_enroll_enrolled_line': pivot_enroll_enrolled_line,
        'report_date': report_date,
        'daily_start': daily_start,
        'str_date': str_date,
        'remain_bus_day': remain_bus_day,
        'bus_date_to_count': bus_date_to_count,
        'warnings': warn,
        'data': {'Enroll': df_enroll, 'Billable': df_billable},
    }
