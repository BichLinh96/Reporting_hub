"""Hàm dùng chung cho Daily & Monthly Sales report.

Chép nguyên logic từ notebook; chỉ thay các biến toàn cục (df_agent, df_line...) bằng tham số
và thay display()/print() bằng việc trả về dữ liệu cảnh báo cho giao diện hiển thị.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from reports.compat import fillna_blank, is_text

RENAMING = {
    'ID': 'ProfileID',
    'ProfileId': 'ProfileID',
    'Assignee': 'SalesAssignee',
    'Name': 'ClientName',
    'CampaignName': 'Campaign',
    'CancelledDate': 'CancellationDate',
    'CancelDeposition': 'CancelDisposition',
    'FirstPaymentClearedDate': 'FirstDepositClearedDate',
    'VendorName': 'Vendor',
    'Frontend Company': 'FrontendCompany',
}

LINE_COLS = ['Vendor', 'Vendor1', 'Line']
AGENT_COLS = ['Agent', 'Position', 'KPI']


# ---------- Chuẩn hoá dữ liệu ----------
def rename_columns(df: pd.DataFrame, renaming=RENAMING) -> pd.DataFrame:
    df = df.copy()
    df.columns = df.columns.astype(str).str.replace(' ', '')   # Xóa space
    return df.rename(columns=renaming)                          # Đổi tên


def find_duplicates(df: pd.DataFrame, column_name: str = 'ProfileID') -> pd.DataFrame:
    """Cảnh báo dữ liệu trùng (thay cho warning_duplicate trong notebook)."""
    if column_name not in df.columns or df.empty:
        return df.iloc[0:0]
    return df[df.duplicated(subset=[column_name], keep=False)]


def convert_date_col(df: pd.DataFrame, normalize: bool) -> None:
    date_cols = [col for col in df.columns if 'Date' in col]
    for col in date_cols:
        s = pd.to_datetime(df[col], errors='coerce')
        df[col] = s.dt.normalize() if normalize else s


def clean_enrolled_debt(df: pd.DataFrame) -> None:
    """Xóa dấu $ và dấu phẩy tại cột EnrolledDebt."""
    if is_text(df['EnrolledDebt']):
        df['EnrolledDebt'] = (df['EnrolledDebt'].str.replace('$', '', regex=False)
                              .str.replace(',', '', regex=False).astype(float))


def vendor_checks(df: pd.DataFrame, df_line: pd.DataFrame, agent_list: set) -> tuple[pd.Series, pd.Series]:
    """Kiểm tra vendor mới + vendor 'Unknown' line (sửa Line tại chỗ như notebook).

    Trả về (new_vendor, vendor_unknown_line).
    """
    vendor_list = set(df_line['Vendor'])
    new_vendor = df.loc[~df['Vendor'].isin(vendor_list), 'Vendor']

    mask = df['Line'].eq('Unknown')
    df.loc[mask & (df['SalesAssignee'].isin(agent_list)), 'Line'] = 'Vietnamese'
    vendor_unknown_line = df.loc[mask & (~df['SalesAssignee'].isin(agent_list)), 'Vendor']
    return new_vendor, vendor_unknown_line


# ---------- Pivot helpers ----------
def merge_ref(df, right_col, df_agent, df_line):
    if right_col == 'SalesAssignee':
        df_merge = df_agent.merge(df, left_on='Agent', right_on=right_col, how='outer')
        df_merge['Agent'] = df_merge['Agent'].fillna(df_merge['SalesAssignee'])
        df_merge.drop(columns=['SalesAssignee'], inplace=True)
    elif right_col == 'Vendor':
        df_merge = df_line.merge(df, on=right_col, how='inner')
    else:
        df_merge = df
    return df_merge


def add_grand_total(df, label_col, sum_col, rate_col):
    grand_total = pd.DataFrame(columns=df.columns)
    first_col = df.columns[0]
    grand_total[first_col] = [label_col]
    for col in sum_col:
        grand_total[col] = df[col].sum()
    for col, (numerator, denominator) in rate_col.items():
        grand_total[col] = grand_total[numerator].div(grand_total[denominator])
    grand_total = fillna_blank(grand_total)
    df = pd.concat([df, grand_total])
    return df


def sort_keep_grandtotal(df, sort_by, total_label, type):  # noqa: A002 — giữ tên tham số như notebook
    total_row = df[df.iloc[:, 0] == total_label]
    df = df[df.iloc[:, 0] != total_label]
    df = df.sort_values(by=sort_by, ascending=type)
    df = pd.concat([df, total_row])
    return df


def create_pivot_enroll(df, group_col):
    pivot_enroll = df.pivot_table(index=group_col, columns='ProfileStatus', values='EnrolledDebt',
                                  aggfunc='sum', margins=True)
    pivot_enroll.fillna(0, inplace=True)
    pivot_enroll.rename(columns={'All': 'Grand Total'}, index={'All': 'Grand Total'}, inplace=True)
    if 'Enrolled' in pivot_enroll.columns:
        cols = pivot_enroll.columns.tolist()
        cols.remove('Enrolled')
        cols.insert(0, 'Enrolled')
        pivot_enroll = pivot_enroll[cols]
    return pivot_enroll.reset_index()


def create_pivot_enroll_enrolled(df, group_col, sum_col, count_col, mean_col, df_agent, df_line):
    pivot_enroll_enrolled = (
        df[df['ProfileStatus'] == 'Enrolled']
        .groupby(group_col)
        .agg(**{sum_col: ('EnrolledDebt', 'sum'),
                count_col: ('EnrolledDebt', 'count'),
                mean_col: ('EnrolledDebt', 'mean')})
        .reset_index()
    )
    pivot_enroll_enrolled = merge_ref(pivot_enroll_enrolled, group_col, df_agent, df_line)
    pivot_enroll_enrolled = add_grand_total(pivot_enroll_enrolled, 'Grand Total', [sum_col, count_col],
                                            {mean_col: (sum_col, count_col)})
    return pivot_enroll_enrolled


def create_pivot_billable(df, group_col, df_agent, df_line):
    pivot_billable = (
        df.groupby(group_col)
        .agg(Total_Billable=('ProfileID', 'count'),
             Has_Report=('HasReport', lambda x: (x == 'Yes').sum()),
             No_Report=('HasReport', lambda x: (x == 'No').sum()))
        .reset_index()
    )
    # bảng rỗng: pandas 3 suy ra kiểu chữ cho cột đếm -> ép về số (pandas 2 vẫn ra cùng kết quả)
    for c in ['Total_Billable', 'Has_Report', 'No_Report']:
        pivot_billable[c] = pd.to_numeric(pivot_billable[c])
    pivot_billable = merge_ref(pivot_billable, group_col, df_agent, df_line)
    pivot_billable = add_grand_total(pivot_billable, 'Grand Total', ['Total_Billable', 'Has_Report', 'No_Report'], {})
    pivot_billable['%_Has_Report'] = (pivot_billable['Has_Report']
                                      .div(pivot_billable['Total_Billable'].replace(0, np.nan)).fillna(0))
    cnt = ['Total_Billable', 'Has_Report', 'No_Report']
    pivot_billable[cnt] = pivot_billable[cnt].fillna(0).astype(int)
    return pivot_billable


def load_ref(ref_line: pd.DataFrame | None, ref_agent: pd.DataFrame | None):
    """Ref.xlsx: sheet Line & Agent (fillna('') như notebook)."""
    df_line = fillna_blank(ref_line) if ref_line is not None else pd.DataFrame(columns=LINE_COLS)
    df_agent = fillna_blank(ref_agent) if ref_agent is not None else pd.DataFrame(columns=AGENT_COLS)
    return df_line, df_agent
