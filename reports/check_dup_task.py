"""Check dup task — logic từ Check_dup_task.ipynb.

Lọc các dòng trùng LiabilityId + Task Name có Status Date cách nhau <= N giờ (mặc định 24h).
"""
from __future__ import annotations

import pandas as pd

from reports.warnings import WarningLog

REQUIRED = ['LiabilityId', 'Task Name', 'Status Date']


def run(df: pd.DataFrame, hours: float = 24) -> dict:
    warn = WarningLog()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        warn.add("File task thiếu cột: " + ", ".join(missing), level="error")
        return {'ok': False, 'warnings': warn}

    df = df.copy()
    raw_dates = df['Status Date']
    df['Status Date'] = pd.to_datetime(df['Status Date'])
    bad = raw_dates[df['Status Date'].isna() & raw_dates.notna()]
    if len(bad):
        warn.add(f"{len(bad)} dòng không đọc được Status Date", data=bad.to_frame())

    df_sorted = df.sort_values(by=['LiabilityId', 'Task Name', 'Status Date'])
    diff_prev = df_sorted.groupby(['LiabilityId', 'Task Name'])['Status Date'].diff()
    diff_next = df_sorted.groupby(['LiabilityId', 'Task Name'])['Status Date'].diff(-1).abs()
    window = pd.Timedelta(hours=hours)
    is_dup = (diff_prev <= window) | (diff_next <= window)
    df_dup_task = df_sorted[is_dup]

    groups = (df_dup_task.groupby(['LiabilityId', 'Task Name']).size().reset_index(name='Số task')
              .sort_values('Số task', ascending=False))
    by_task = df_dup_task.groupby('Task Name').size().reset_index(name='Số dòng').sort_values('Số dòng', ascending=False)
    by_assignee = None
    if 'Assigned To' in df_dup_task.columns:
        by_assignee = (df_dup_task.groupby('Assigned To').size().reset_index(name='Số dòng')
                       .sort_values('Số dòng', ascending=False))

    return {
        'ok': True,
        'warnings': warn,
        'df_dup_task': df_dup_task,
        'groups': groups,
        'by_task': by_task,
        'by_assignee': by_assignee,
        'metrics': {'total': len(df), 'dup_rows': len(df_dup_task), 'dup_groups': len(groups),
                    'liabilities': df_dup_task['LiabilityId'].nunique()},
    }
