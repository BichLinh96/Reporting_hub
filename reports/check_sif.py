"""Check upload SIF — logic từ Check_upload_SIF.ipynb."""
from __future__ import annotations

import numpy as np
import pandas as pd

from reports.compat import to_str
from reports.warnings import WarningLog

NEEDED_COL = [
    "Profile Id", "Liability Id", "Account Number", "Current Creditor Name", "Client Name", "Profile Status",
    "Negotiator", "Day Past Due", "SIF Uploaded Date", "Settlement Payment Created Date", " Disposition",
    "totalCreditorPayments",
]
FREE_SIF_KEYWORDS = ['goldman sachs', 'merrick', 'ollo / ally', 'mercury', 'citibank']
LINK_PREFIX = "https://vn.ssicrm.com/liability/"
CHECK_NOTE = ["not sif", "old sif"]


def check_free_sif(row):
    creditor = str(row['Current Creditor Name']).lower() if pd.notnull(row['Current Creditor Name']) else ""
    payments = row['totalCreditorPayments'] if pd.notnull(row['totalCreditorPayments']) else 0

    if any(keyword in creditor for keyword in FREE_SIF_KEYWORDS):
        return 'Y'
    if 'synchrony' in creditor and payments > 3:
        return 'Y'
    if 'chase' in creditor and payments > 4:
        return 'Y'
    return 'N'


def make_check_note(request_freesif, not_sif):
    def check_note(row):
        lib_id = row['Liability Id']
        if lib_id in request_freesif:
            return 'request freesif'
        if lib_id in not_sif:
            return 'not sif'
        sif_date = pd.to_datetime(row['SIF Uploaded Date'], errors='coerce')
        payment_date = pd.to_datetime(row['Settlement Payment Created Date'], errors='coerce')
        if pd.notnull(sif_date) and pd.notnull(payment_date):
            diff_months = (payment_date.year - sif_date.year) * 12 + (payment_date.month - sif_date.month)
            if payment_date > sif_date and diff_months >= 2:
                return 'old sif'
        return np.nan
    return check_note


def run(df_1: pd.DataFrame, df_2: pd.DataFrame, request_freesif=(), not_sif=()) -> dict:
    """df_1: SettlementAccountList (có totalCreditorPayments); df_2: export (danh sách account)."""
    warn = WarningLog()
    request_freesif = [str(x).strip() for x in request_freesif if str(x).strip()]
    not_sif = [str(x).strip() for x in not_sif if str(x).strip()]

    for col in ['Account Number', 'totalCreditorPayments']:
        if col not in df_1.columns:
            warn.add(f"File SettlementAccountList thiếu cột '{col}'", level="error")
    for col in ['Liability Id', 'Account Number', 'Current Creditor Name', 'SIF Uploaded Date',
                'Settlement Payment Created Date', 'Negotiator']:
        if col not in df_2.columns:
            warn.add(f"File export thiếu cột '{col}'", level="error")
    if any(w.level == "error" for w in warn.items):
        return {'ok': False, 'warnings': warn}

    missing_optional = [c for c in NEEDED_COL if c not in df_2.columns and c != 'totalCreditorPayments']
    if missing_optional:
        warn.add("File export không có cột: " + ", ".join(repr(c) for c in missing_optional),
                 "Các cột này sẽ không xuất hiện trong kết quả.", level="info")

    cols_to_extract = [col for col in NEEDED_COL if col in df_2.columns]
    df_new = df_2[cols_to_extract].copy()
    df_1_subset = df_1[['Account Number', 'totalCreditorPayments']]

    dup_acc = df_1_subset[df_1_subset.duplicated('Account Number', keep=False)]
    if len(dup_acc):
        warn.add(f"SettlementAccountList có {dup_acc.shape[0]} dòng trùng Account Number",
                 "Khi ghép sẽ sinh thêm dòng trong kết quả.", data=dup_acc, export_name="duplicate_account")

    df_final = pd.merge(df_new, df_1_subset, on='Account Number', how='left')
    df_final['Link'] = LINK_PREFIX + to_str(df_final["Liability Id"]) + "?tab=5"
    df_final['Free-sif'] = df_final.apply(check_free_sif, axis=1)
    df_final['Note'] = df_final.apply(make_check_note(request_freesif, not_sif), axis=1)

    df_exp = df_final[df_final["SIF Uploaded Date"].isnull() | df_final["Note"].isin(CHECK_NOTE)]
    df_exp = df_exp.sort_values(by="Negotiator", kind="stable")  # giữ thứ tự file trong cùng Negotiator

    not_found = [x for x in request_freesif + not_sif if x not in set(to_str(df_final['Liability Id']))]
    if not_found:
        warn.add(f"{len(not_found)} Liability Id trong danh sách request/not sif không có trong file export",
                 data=pd.DataFrame({'Liability Id': not_found}), level="info")

    return {
        'ok': True,
        'warnings': warn,
        'df_final': df_final,
        'df_exp': df_exp,
        'metrics': {
            'total': len(df_final),
            'missing_sif': int(df_final["SIF Uploaded Date"].isnull().sum()),
            'old_sif': int((df_final['Note'] == 'old sif').sum()),
            'not_sif': int((df_final['Note'] == 'not sif').sum()),
            'free_sif': int((df_final['Free-sif'] == 'Y').sum()),
            'exported': len(df_exp),
        },
    }
