"""Audit SIF report — logic từ Audit_SIF_report.ipynb."""
from __future__ import annotations

import numpy as np
import pandas as pd

from reports.compat import fillna_blank
from reports.warnings import WarningLog

AUDIT_COLS = ['Profile Id', 'Account Number', 'Liability Id', 'Link', 'Negotiator', 'Client Name',
              'Current Creditor Name', 'OriginalCreditorName', 'Status']
TASK_COLS = ['Status', 'Details', 'LiabilityId']
CODE_COLS = ['Fault code', 'Department', 'Group of fault', 'Fault', 'Critical']

DEPT = {'1': 'Nego', '2': 'Billing', '3': 'AM', '4': 'Creditor', '5': 'System'}


def add_grand_total_v1(df, label_col, sum_col, rate_col):
    """Phiên bản đầu trong notebook (dùng cho bảng theo bộ phận & audit result)."""
    grand_total = pd.DataFrame(columns=df.columns)
    first_col = df.columns[0]
    grand_total[first_col] = [label_col]
    for col in sum_col:
        grand_total[col] = df[col].sum()
    for col, (numerator, denominator) in rate_col.items():
        grand_total[col] = grand_total[numerator].div(grand_total[denominator])
    grand_total = fillna_blank(grand_total)
    return pd.concat([df, grand_total])


def add_grand_total(df, label_col, sum_col, rate_col):
    """Phiên bản sau trong notebook (định nghĩa lại ở cell 11, dùng cho các bảng còn lại)."""
    first_col = df.columns[0]
    grand_total = pd.DataFrame({first_col: [label_col]})
    for col in sum_col:
        grand_total[col] = df[col].sum()
    for col, (numerator, denominator) in rate_col.items():
        grand_total[col] = grand_total[numerator].div(grand_total[denominator])
    return pd.concat([df, grand_total])


def _code_to_str(v):
    if pd.isna(v):
        return v
    if isinstance(v, (int, float, np.integer, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v).strip()


def check_columns(df, cols, name, warn: WarningLog) -> bool:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        warn.add(f"File '{name}' thiếu cột: {', '.join(missing)}", level="error")
        return False
    return True


def run(df_audit: pd.DataFrame, df_task: pd.DataFrame, df_code: pd.DataFrame) -> dict:
    warn = WarningLog()
    ok = (check_columns(df_audit, AUDIT_COLS, 'Audit SIF', warn)
          & check_columns(df_task, TASK_COLS, 'Task list', warn)
          & check_columns(df_code, CODE_COLS, 'Fault code', warn))
    if not ok:
        return {'warnings': warn, 'ok': False}

    df_audit = df_audit[AUDIT_COLS]
    df_audit = df_audit[~df_audit['Status'].isnull()].copy()

    df_task = df_task[df_task['Status'] != 'Closed']
    df_task = df_task[df_task['Details'].astype(str).str[0].str.isdigit().fillna(False)
                      & df_task['Details'].notna()].copy()
    df_task['Code'] = df_task['Details'].str[:6]
    df_task = df_task[df_task['Code'] != '000000']

    df_code = df_code.copy()
    df_code['Fault code'] = df_code['Fault code'].map(_code_to_str)  # Excel hay đọc mã toàn số thành int
    df_code['Group of fault'] = df_code['Group of fault'].ffill()

    df_task = df_task.merge(df_code[CODE_COLS], left_on='Code', right_on='Fault code', how='outer')
    df_task.loc[df_task['Department'].isna(), 'Department'] = df_task['Code'].str[0].map(DEPT)

    # Cảnh báo: mã lỗi có trong task nhưng không có trong bảng Fault code
    unknown_codes = df_task.loc[df_task['Fault code'].isna() & df_task['Code'].notna(), 'Code']
    if len(unknown_codes):
        warn.add(f"{unknown_codes.nunique()} mã lỗi trong Task list không có trong file Fault code",
                 data=unknown_codes.value_counts().rename_axis('Code').reset_index(name='Số task'))

    df_fault = df_audit.merge(df_task, left_on='Liability Id', right_on='LiabilityId', how='left')

    # ---- Tổng số lỗi theo bộ phận ----
    df_fault_by_dept = df_fault.groupby('Department').size().reset_index(name='Count of faults')
    df_fault_by_dept = add_grand_total_v1(df_fault_by_dept, 'Grand Total', sum_col=['Count of faults'], rate_col={})

    # ---- Fault / No Fault ----
    total_unique_accounts = df_audit['Liability Id'].nunique()
    fault_accounts = df_fault.loc[df_fault['Fault'].notna(), 'Liability Id'].nunique()
    no_fault_accounts = total_unique_accounts - fault_accounts
    df_audit_result = pd.DataFrame({'Category': ['Fault', 'No Fault'], 'Count': [fault_accounts, no_fault_accounts]})
    df_audit_result['Percentage'] = (df_audit_result['Count'] / total_unique_accounts * 100).round(2)
    df_audit_result_with_total = add_grand_total_v1(df_audit_result, 'Grand Total',
                                                    sum_col=['Count', 'Percentage'], rate_col={})

    # ---- Breakdown fault ----
    df_faults_only = df_fault[df_fault['Fault'].notna()]
    total_individual_faults = len(df_faults_only)
    df_breakdown_fault = df_faults_only.groupby(['Group of fault', 'Fault']).size().reset_index(name='Count of Fault')
    df_breakdown_fault['Percentage of Fault'] = (df_breakdown_fault['Count of Fault'] / total_individual_faults * 100).round(1)
    df_breakdown_fault['Percentage of Group'] = (df_breakdown_fault.groupby('Group of fault')['Percentage of Fault']
                                                 .transform('sum').round(2))
    df_breakdown_fault = df_breakdown_fault.sort_values(by=['Percentage of Group', 'Group of fault', 'Percentage of Fault'],
                                                        ascending=[False, True, False])
    breakdown_chart = df_breakdown_fault.copy()
    df_breakdown_fault = add_grand_total(df=df_breakdown_fault, label_col='Grand Total',
                                         sum_col=['Count of Fault', 'Percentage of Fault'], rate_col={})
    df_breakdown_fault.loc[df_breakdown_fault['Group of fault'] == 'Grand Total', 'Percentage of Fault'] = 100
    df_breakdown_fault = df_breakdown_fault.sort_values(by=['Percentage of Group', 'Group of fault', 'Percentage of Fault'],
                                                        ascending=[False, True, False])

    # ---- NEGOTIATOR ----
    df_audit['Negotiator'] = df_audit['Negotiator'].fillna('Unknown')
    df_fault['Negotiator'] = df_fault['Negotiator'].fillna('Unknown')
    df_fault_nego = df_fault[df_fault['Department'] == 'Nego']

    total_audited = (df_audit.groupby('Negotiator')['Liability Id'].nunique().reset_index()
                     .rename(columns={'Liability Id': 'Số acc đã audit'}))
    fault_accounts_nego = (df_fault_nego.groupby('Negotiator')['Liability Id'].nunique().reset_index()
                           .rename(columns={'Liability Id': 'Số acc phát hiện lỗi'}))
    df_fault_by_negotiator = pd.merge(total_audited, fault_accounts_nego, on='Negotiator', how='left')
    df_fault_by_negotiator['Số acc phát hiện lỗi'] = df_fault_by_negotiator['Số acc phát hiện lỗi'].fillna(0).astype(int)
    df_fault_by_negotiator['% Fault'] = (df_fault_by_negotiator['Số acc phát hiện lỗi']
                                         / df_fault_by_negotiator['Số acc đã audit'] * 100).round(1)
    df_fault_by_negotiator = df_fault_by_negotiator.sort_values(by='% Fault', ascending=False)
    df_fault_by_negotiator_with_total = add_grand_total(df=df_fault_by_negotiator, label_col='Grand Total',
                                                        sum_col=['Số acc đã audit', 'Số acc phát hiện lỗi'], rate_col={})

    df_fault_count_by_nego = (df_fault_nego.groupby('Negotiator').size().reset_index(name='Count of fault')
                              .sort_values(by='Count of fault', ascending=False))

    df_faults_by_negotiator = df_fault_nego[df_fault_nego['Fault'].notna()]
    df_breakdown_negotiator_fault = (df_faults_by_negotiator.groupby(['Negotiator', 'Fault']).size()
                                     .reset_index(name='Count of Code')
                                     .sort_values(by=['Negotiator', 'Count of Code'], ascending=[True, False]))
    df_breakdown_negotiator_fault = add_grand_total(df_breakdown_negotiator_fault, 'Grand total',
                                                    sum_col=['Count of Code'], rate_col={})

    df_critical_faults = df_fault_nego[df_fault_nego['Fault'].notna()][['Negotiator', 'Critical']]
    df_critical_fault_counts = df_critical_faults.groupby(['Negotiator', 'Critical']).size().unstack(fill_value=0)
    df_critical_fault_counts.rename(columns={0.0: 'Non-critical', 1.0: 'Critical'}, inplace=True)
    for c in ['Non-critical', 'Critical']:  # đảm bảo đủ cột khi tháng đó không có loại lỗi nào
        if c not in df_critical_fault_counts.columns:
            df_critical_fault_counts[c] = 0
    df_critical_fault_counts['Grand Total'] = df_critical_fault_counts['Critical'] + df_critical_fault_counts['Non-critical']
    df_critical_fault_counts = df_critical_fault_counts.reset_index()
    df_critical_fault_counts.columns.name = None
    df_critical_fault_counts = df_critical_fault_counts.sort_values(by='Critical', ascending=False)
    df_critical_fault_counts = add_grand_total(df=df_critical_fault_counts, label_col='Grand Total',
                                               sum_col=['Non-critical', 'Critical', 'Grand Total'], rate_col={})

    data_fault = fillna_blank(df_fault.drop(columns='Fault code'))

    return {
        'ok': True,
        'warnings': warn,
        'fault_by_dept': df_fault_by_dept,
        'audit_result': df_audit_result_with_total,
        'audit_result_plot': df_audit_result,
        'breakdown_fault': df_breakdown_fault,
        'breakdown_chart': breakdown_chart,
        'fault_by_negotiator': df_fault_by_negotiator_with_total,
        'fault_by_negotiator_plot': df_fault_by_negotiator,
        'fault_count_by_nego': df_fault_count_by_nego,
        'breakdown_negotiator_fault': df_breakdown_negotiator_fault,
        'critical_fault_counts': df_critical_fault_counts,
        'data_fault': data_fault,
        'metrics': {'accounts': total_unique_accounts, 'fault_accounts': fault_accounts,
                    'faults': total_individual_faults},
    }


def style_table(df, title=None, pct_cols=None, total_label=None):
    """Chép nguyên từ notebook: format bảng hiển thị."""
    df = df.copy().reset_index(drop=True)
    pct_cols = pct_cols or []
    first_col = df.columns[0]

    def _fmt(val, is_pct):
        if val is None or (isinstance(val, float) and pd.isna(val)) or (isinstance(val, str) and val == ''):
            return ''
        if is_pct:
            try:
                return f'{float(val):,.1f}%'
            except (TypeError, ValueError):
                return val
        if isinstance(val, (int, float, np.integer, np.floating)):
            fval = float(val)
            return f'{int(fval):,}' if fval.is_integer() else f'{fval:,.2f}'
        return val

    formatters = {col: (lambda v, p=(col in pct_cols): _fmt(v, p)) for col in df.columns}

    def _highlight_total(row):
        if total_label and str(row[first_col]).strip().lower() == total_label.strip().lower():
            return ['background-color:#1F3864;color:white;font-weight:600'] * len(row)
        return [''] * len(row)

    styler = (
        df.style.hide(axis='index').format(formatters).apply(_highlight_total, axis=1)
        .set_table_styles([
            {'selector': 'th', 'props': [('background-color', '#2E5090'), ('color', 'white'),
                                         ('font-weight', 'bold'), ('text-align', 'center'),
                                         ('padding', '8px 14px'), ('border', '1px solid #d9d9d9')]},
            {'selector': 'td', 'props': [('padding', '6px 14px'), ('border', '1px solid #e6e6e6'),
                                         ('text-align', 'center')]},
            {'selector': 'tbody tr:nth-child(even)', 'props': [('background-color', '#f5f7fa')]},
            {'selector': 'caption', 'props': [('caption-side', 'top'), ('font-size', '15px'), ('font-weight', 'bold'),
                                              ('color', '#1F3864'), ('text-align', 'left'),
                                              ('padding', '4px 0 10px 0')]},
            {'selector': '', 'props': [('border-collapse', 'collapse')]},
        ], overwrite=False)
        .set_properties(**{'font-family': 'Arial, sans-serif', 'font-size': '13px'})
    )
    if title:
        styler = styler.set_caption(title)
    return styler
