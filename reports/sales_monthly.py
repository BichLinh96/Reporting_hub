"""Monthly Sales report — logic từ Monthly_Sales_report_formatted.ipynb."""
from __future__ import annotations

import pandas as pd

from reports.sales_common import (
    add_grand_total, clean_enrolled_debt, convert_date_col, create_pivot_billable, create_pivot_enroll,
    create_pivot_enroll_enrolled, find_duplicates, load_ref, merge_ref, rename_columns,  # noqa: F401
    sort_keep_grandtotal, vendor_checks,
)
from reports.compat import to_str
from reports.warnings import WarningLog
import numpy as np

COL_TO_GET = ['ProfileID', 'ClientName', 'Campaign', 'HasReport', 'BillingStatus', 'BillingDate',
              'ProfileStatus', 'EnrolledDate', 'EnrolledDebt', 'SalesAssignee', 'FirstDepositClearedDate',
              'PausedDate', 'CancellationDate', 'DraftRecoveryDate', 'Vendor', 'CancelDisposition']

INPUTS = {  # key: nhãn hiển thị
    'enroll': 'Enroll',
    'billable': 'Billable',
    '1stDraft': 'First Draft Cleared',
    'cancel': 'Cancelled',
}


def default_month_end(today: pd.Timestamp | None = None) -> pd.Timestamp:
    today = (today or pd.Timestamp.today()).normalize()
    return today.replace(day=1) - pd.Timedelta(days=1)


def create_perform_report(df1, df2, group_col, sort_col):
    pivot_perform = df1.merge(df2, on=group_col, how='outer')
    pivot_perform.fillna(0, inplace=True)
    pivot_perform = sort_keep_grandtotal(pivot_perform, sort_by=sort_col, total_label='Grand Total', type=False)
    pivot_perform['Tỉ lệ convert'] = (pivot_perform['Count_enrolled']
                                      .div(pivot_perform['Total_Billable'].replace(0, np.nan)).fillna(0))
    pivot_perform['KPI'] = pd.to_numeric(pivot_perform['KPI'], errors='coerce')
    pivot_perform['Tỉ lệ Target'] = (pivot_perform['Total_Enrolled_Debt']
                                     .div(pivot_perform['KPI'].replace(0, np.nan)).fillna(0))
    return pivot_perform


def create_pivot_cancel(df, group_col):
    pivot_cancel = df.pivot_table(index=group_col, columns='FirstDepositCleared', values='EnrolledDebt',
                                  aggfunc=['sum', 'count'], margins=True, margins_name='Grand Total',
                                  fill_value=0).reset_index()
    pivot_cancel = pivot_cancel.reindex(columns=[
        (group_col, ''), ('sum', 1), ('count', 1), ('sum', 0), ('count', 0),
        ('sum', 'Grand Total'), ('count', 'Grand Total')])
    pivot_cancel.columns = pd.MultiIndex.from_tuples([
        (group_col, ''),
        ('1st deposit cleared - Yes', 'Sum of enrolled debt'),
        ('1st deposit cleared - Yes', 'Count'),
        ('1st deposit cleared - No', 'Sum of enrolled debt'),
        ('1st deposit cleared - No', 'Count'),
        ('Grand Total', 'Sum'),
        ('Grand Total', 'Count')])
    pivot_cancel[('Grand Total', 'Count')] = pivot_cancel[('Grand Total', 'Count')].fillna(0).astype(int)
    pivot_cancel = sort_keep_grandtotal(pivot_cancel, sort_by=('Grand Total', 'Sum'),
                                        total_label='Grand Total', type=False)
    return pivot_cancel


def run(raw: dict[str, pd.DataFrame | None], ref_line, ref_agent, month_end: pd.Timestamp) -> dict:
    """raw: {'enroll': df|None, 'billable': ..., '1stDraft': ..., 'cancel': ...}"""
    warn = WarningLog()

    # ---- Load (file thiếu -> DataFrame rỗng, như notebook) ----
    dataset = {}
    for key in INPUTS:
        if raw.get(key) is None:
            warn.add(f"Chưa có file '{INPUTS[key]}'",
                     f"Dùng bảng rỗng cho '{key}' — các bảng liên quan sẽ trống.", level="info")
            dataset[key] = pd.DataFrame(columns=COL_TO_GET)
        else:
            dataset[key] = raw[key]
    df_line, df_agent = load_ref(ref_line, ref_agent)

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
        'df_1stDraft': dataset['1stDraft'].reindex(columns=COL_TO_GET),
        'df_cancel': dataset['cancel'].reindex(columns=COL_TO_GET),
    }

    # ---- Chỉnh datatype ----
    for df in new_dataset.values():
        convert_date_col(df, normalize=False)
        df['ProfileStatus'] = to_str(df['ProfileStatus']).str.title()
        clean_enrolled_debt(df)
    df_agent['KPI'] = pd.to_numeric(df_agent['KPI'], errors='coerce')
    df_line['KPI'] = pd.to_numeric(df_line['KPI'], errors='coerce')

    # ---- Merge LINE ----
    agent_list = set(df_agent['Agent'])
    for key, df in new_dataset.items():
        df['Vendor'] = to_str(df['Vendor'])
        new_dataset[key] = df.merge(right=df_line, on='Vendor', how='left')

    # ---- Kiểm tra vendor mới / vendor unknown line ----
    for key, df in new_dataset.items():
        new_vendor, unknown = vendor_checks(df, df_line, agent_list)
        label = key.replace('df_', '')
        if new_vendor.shape[0] > 0:
            warn.add(f"[{label}] New vendor: {new_vendor.nunique()} vendor ({new_vendor.shape[0]} dòng)",
                     data=new_vendor.value_counts().rename_axis('Vendor').reset_index(name='Số dòng'))
        if unknown.shape[0] > 0:
            warn.add(f"[{label}] Vendor unknown line: {unknown.nunique()} vendor ({unknown.shape[0]} dòng)",
                     data=unknown.value_counts().rename_axis('Vendor').reset_index(name='Số dòng'))

    df_enroll = new_dataset['df_enroll']
    df_billable = new_dataset['df_billable']
    df_1stDraft = new_dataset['df_1stDraft']
    df_cancel = new_dataset['df_cancel']

    # ---- Cảnh báo: thiếu / trống cột lý do hủy (bảng Cancel theo Disposition sẽ trống) ----
    if raw.get('cancel') is not None and len(dataset['cancel']):
        if 'CancelDisposition' not in dataset['cancel'].columns:
            warn.add("[Cancelled] Không tìm thấy cột CancelDisposition",
                     "File Cancelled không có cột 'CancelDisposition' hoặc 'CancelDeposition' (đã bỏ khoảng trắng) "
                     "→ 2 bảng 'Cancel theo Disposition' sẽ trống. Kiểm tra lại tên cột trong file.",
                     data=pd.DataFrame({'Các cột đang có trong file Cancelled': list(dataset['cancel'].columns)}),
                     export_name="cancelled_columns")
        else:
            blank = to_str(df_cancel['CancelDisposition']).str.strip().replace({'nan': '', 'None': ''}).eq('')
            for line in ['Vietnamese', 'English']:
                m = df_cancel['Line'] == line
                if m.any() and blank[m].all():
                    warn.add(f"[Cancelled] Cột CancelDisposition trống toàn bộ ở line {line}",
                             f"{int(m.sum())} account cancel line {line} đều không có lý do hủy "
                             f"→ bảng 'Cancel theo Disposition ({line})' sẽ trống.")
                elif m.any() and blank[m].any():
                    warn.add(f"[Cancelled] {int(blank[m].sum())} account line {line} không có CancelDisposition",
                             "Các account này không được đếm trong bảng Cancel theo Disposition "
                             "(nhưng vẫn có trong bảng Cancel theo Agent/Vendor).",
                             data=df_cancel[m & blank][['ProfileID', 'ClientName', 'SalesAssignee', 'Vendor',
                                                        'EnrolledDebt', 'CancellationDate']],
                             export_name=f"cancel_no_disposition_{line.lower()}")

    # ---- Cần đổi status về trước month end ----
    cutoff = month_end.normalize() + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)  # hết ngày cuối tháng
    need_fix_status = pd.concat([df[(df['PausedDate'] > cutoff) | (df['CancellationDate'] > cutoff) |
                                    (df['DraftRecoveryDate'] > cutoff)] for df in new_dataset.values()])
    if need_fix_status.shape[0] > 0:
        warn.add(f"WARNING: {need_fix_status.shape[0]} row need to change status back to before month end",
                 data=need_fix_status, level="error", export_name="need_fix_status")

    # ---- Xử lý từng bảng ----
    df_billable = df_billable[(df_billable['Line'] == 'Vietnamese') & (df_billable['BillingStatus'] == 'BILLABLE')]

    df_1stDraft = df_1stDraft[df_1stDraft['ProfileStatus'] == 'Enrolled'].copy()
    df_1stDraft['Days'] = (df_1stDraft['FirstDepositClearedDate'] - df_1stDraft['EnrolledDate']).dt.days
    df_1stDraft['Phân Loại'] = df_1stDraft['Days'].apply(lambda x: ">60 days" if x > 60 else "<60 days")

    df_cancel = df_cancel[df_cancel['ProfileStatus'] == 'Cancelled'].copy()
    df_cancel['FirstDepositCleared'] = df_cancel['FirstDepositClearedDate'].apply(lambda x: 1 if pd.notna(x) else 0)

    # ---- PIVOT ----
    df_enroll_Vie = df_enroll[df_enroll['Line'] == 'Vietnamese']
    df_enroll_Eng = df_enroll[df_enroll['Line'] == 'English']
    pivot_enroll_line = create_pivot_enroll(df_enroll, 'Line')
    pivot_enroll_Eng_vendor = create_pivot_enroll(df_enroll_Eng, 'Vendor')

    a, l = df_agent, df_line
    pivot_enroll_enrolled_line = create_pivot_enroll_enrolled(df_enroll, 'Line', 'Total_Enrolled_Debt', 'Count', 'Average', a, l)
    pivot_enroll_enrolled_Vie_agent = create_pivot_enroll_enrolled(df_enroll_Vie, 'SalesAssignee', 'Total_Enrolled_Debt', 'Count_enrolled', 'Average', a, l)
    pivot_enroll_enrolled_Vie_vendor = create_pivot_enroll_enrolled(df_enroll_Vie, 'Vendor', 'Total_Enrolled_Debt', 'Count_enrolled', 'Average', a, l)
    pivot_enroll_enrolled_Vie_vendor = pivot_enroll_enrolled_Vie_vendor.drop(columns=['Line']).sort_values(by='Vendor1')

    df_billable_Vie = df_billable[df_billable['Line'] == 'Vietnamese']
    pivot_billable_agent = create_pivot_billable(df_billable_Vie, 'SalesAssignee', a, l)
    pivot_billable_vendor = create_pivot_billable(df_billable_Vie, 'Vendor', a, l).drop(columns=['Line']).sort_values(by='Vendor1')

    pivot_perform_agent = create_perform_report(pivot_billable_agent, pivot_enroll_enrolled_Vie_agent,
                                                ['Agent', 'Position', 'KPI'], 'Total_Enrolled_Debt')
    pivot_perform_agent['Note'] = ''

    pivot_perform_vendor = create_perform_report(pivot_billable_vendor, pivot_enroll_enrolled_Vie_vendor,
                                                 ['Vendor', 'Vendor1', 'KPI'], 'Vendor1')
    pivot_perform_vendor['Target'] = ''
    cols = pivot_perform_vendor.columns.tolist()
    cols.remove('Vendor1'); cols.insert(0, 'Vendor1')
    cols.remove('Target'); cols.insert(3, 'Target')
    cols.remove('Tỉ lệ Target'); cols.insert(4, 'Tỉ lệ Target')
    pivot_perform_vendor = pivot_perform_vendor[cols]

    pivot_1stDraft = df_1stDraft.pivot_table(index='Line', columns='Phân Loại', values='EnrolledDebt',
                                             aggfunc=['sum', 'count'], margins=True, margins_name='Grand Total',
                                             fill_value=0)
    pivot_1stDraft = pivot_1stDraft.reindex(columns=[('sum', '>60 days'), ('count', '>60 days'),
                                                     ('sum', '<60 days'), ('count', '<60 days'),
                                                     ('sum', 'Grand Total'), ('count', 'Grand Total')])
    pivot_1stDraft.columns = pd.MultiIndex.from_tuples([
        ('First Deposit Cleared Date - Enrolled date > 60 days', 'Sum of EnrolledDebt'),
        ('First Deposit Cleared Date - Enrolled date > 60 days', 'Count'),
        ('First Deposit Cleared Date - Enrolled date < 60 days', 'Sum of EnrolledDebt'),
        ('First Deposit Cleared Date - Enrolled date < 60 days', 'Count'),
        ('Grand Total', 'Sum of EnrolledDebt'),
        ('Grand Total', 'Count')])
    pivot_1stDraft['Tỷ lệ First Payment Cleared Date - Enrolled date < 60 days'] = (
        pivot_1stDraft.iloc[:, 3] / pivot_1stDraft[('Grand Total', 'Count')])
    pivot_1stDraft = pivot_1stDraft.reset_index()

    df_cancel_Vie = df_cancel[df_cancel['Line'] == 'Vietnamese']
    df_cancel_Eng = df_cancel[df_cancel['Line'] == 'English']
    pivot_cancel_Vie_agent = create_pivot_cancel(df_cancel_Vie, 'SalesAssignee')
    pivot_cancel_Vie_dispo = create_pivot_cancel(df_cancel_Vie, 'CancelDisposition')
    pivot_cancel_Eng_vendor = create_pivot_cancel(df_cancel_Eng, 'Vendor')
    pivot_cancel_Eng_dispo = create_pivot_cancel(df_cancel_Eng, 'CancelDisposition')

    report_sections = {
        'ENROLL': [
            ('Enrolled theo Line', pivot_enroll_line),
            ('Enrolled Debt theo Line', pivot_enroll_enrolled_line),
            ('Enrolled theo Vendor (English)', pivot_enroll_Eng_vendor),
        ],
        'PERFORMANCE': [
            ('Performance theo Agent', pivot_perform_agent),
            ('Performance theo Vendor', pivot_perform_vendor.drop(columns=['KPI', 'Target', 'Tỉ lệ Target'])),
        ],
        'FIRST DRAFT CLEAR': [
            ('Cleared 1st payment', pivot_1stDraft),
        ],
        'CANCEL': [
            ('Cancel theo Agent (Vietnamese)', pivot_cancel_Vie_agent),
            ('Cancel theo Disposition (Vietnamese)', pivot_cancel_Vie_dispo),
            ('Cancel theo Vendor (English)', pivot_cancel_Eng_vendor),
            ('Cancel theo Disposition (English)', pivot_cancel_Eng_dispo),
        ],
    }

    # Grand Total = tổng các số đang hiển thị (tránh lệch do làm tròn khi hiển thị không có số lẻ)
    from reports.monthly_render import reconcile_totals
    report_sections = {sec: [(name, reconcile_totals(df)) for name, df in tables]
                       for sec, tables in report_sections.items()}

    return {
        'report_sections': report_sections,
        'warnings': warn,
        'need_fix_status': need_fix_status,
        'data': {'Enroll': df_enroll, 'Billable': df_billable, 'FirstDraft': df_1stDraft, 'Cancel': df_cancel},
        'pivots': {'perform_agent': pivot_perform_agent, 'enroll_enrolled_line': pivot_enroll_enrolled_line},
    }
