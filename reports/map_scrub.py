"""Map scrub account — logic từ Map_scrub_account.ipynb (map_accounts.py).

Đối soát Account # (Sheet1) với Account Number (export) trong cùng Profile ID:
EXACT -> SUBSTRING -> MASKED -> FUZZY (>= ngưỡng, mặc định 0.75).
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

import pandas as pd

from reports.warnings import WarningLog

DEFAULT_FUZZY_THRESHOLD = 0.75


def clean_str(val):
    """Chuẩn hóa chuỗi: bỏ khoảng trắng, ép kiểu str"""
    if pd.isna(val):
        return ""
    val_str = str(val).strip()
    if val_str.endswith(".0"):  # Tránh lỗi pandas tự ép số nguyên thành float .0
        val_str = val_str[:-2]
    return val_str


def is_masked_match(short_acc, long_acc):
    """Kiểm tra nếu một trong hai có dạng 1234****5678 và khớp với số kia"""
    pattern = None
    target = None
    if "*" in short_acc or "x" in short_acc.lower():
        pattern = short_acc
        target = long_acc
    elif "*" in long_acc or "x" in long_acc.lower():
        pattern = long_acc
        target = short_acc
    if pattern and target:
        regex_pattern = "^" + re.escape(pattern).replace(r"\*", r"\d").replace("x", r"\d").replace("X", r"\d") + "$"
        try:
            return bool(re.match(regex_pattern, target))
        except Exception:  # noqa: BLE001
            return False
    return False


def find_best_match(acc_sheet1, export_accounts, fuzzy_threshold=DEFAULT_FUZZY_THRESHOLD):
    if not acc_sheet1 or not len(export_accounts):
        return None, "NO_DATA", 0.0
    acc_sheet1_clean = re.sub(r"[\s\-_]", "", acc_sheet1)

    for exp_acc in export_accounts:                       # 1. Khớp tuyệt đối
        exp_clean = re.sub(r"[\s\-_]", "", exp_acc)
        if acc_sheet1_clean == exp_clean:
            return exp_acc, "EXACT_MATCH", 1.0
    for exp_acc in export_accounts:                       # 2. Chuỗi con
        exp_clean = re.sub(r"[\s\-_]", "", exp_acc)
        if acc_sheet1_clean in exp_clean or exp_clean in acc_sheet1_clean:
            return exp_acc, "SUBSTRING_MATCH", 0.95
    for exp_acc in export_accounts:                       # 3. Masked
        if is_masked_match(acc_sheet1, exp_acc):
            return exp_acc, "MASKED_MATCH", 0.90
    best_candidate, best_score = None, 0.0                # 4. Fuzzy
    for exp_acc in export_accounts:
        exp_clean = re.sub(r"[\s\-_]", "", exp_acc)
        score = SequenceMatcher(None, acc_sheet1_clean, exp_clean).ratio()
        if score > best_score:
            best_score = score
            best_candidate = exp_acc
    if best_score >= fuzzy_threshold:
        return best_candidate, "FUZZY_MATCH", round(best_score, 2)
    return None, "NO_CLOSE_MATCH", round(best_score, 2)


def run(df_sheet1: pd.DataFrame, df_export: pd.DataFrame, fuzzy_threshold=DEFAULT_FUZZY_THRESHOLD) -> dict:
    warn = WarningLog()
    for c in ["Profile ID", "Account #"]:
        if c not in df_sheet1.columns:
            warn.add(f"Sheet cần map thiếu cột '{c}'", level="error")
    for c in ["Profile Id", "Account Number"]:
        if c not in df_export.columns:
            warn.add(f"Sheet export thiếu cột '{c}'", level="error")
    if len(warn):
        return {'ok': False, 'warnings': warn}

    df_sheet1 = df_sheet1.copy()
    df_export = df_export.copy()
    df_sheet1["Profile ID"] = df_sheet1["Profile ID"].apply(clean_str)
    df_sheet1["Account #"] = df_sheet1["Account #"].apply(clean_str)
    df_export["Profile Id"] = df_export["Profile Id"].apply(clean_str)
    df_export["Account Number"] = df_export["Account Number"].apply(clean_str)

    export_grouped = df_export.groupby("Profile Id")["Account Number"].unique().to_dict()

    matched_accs, match_types, match_scores = [], [], []
    for _, row in df_sheet1.iterrows():
        p_id, acc = row["Profile ID"], row["Account #"]
        if not p_id or p_id not in export_grouped:
            matched_accs.append("")
            match_types.append("PROFILE_NOT_IN_EXPORT")
            match_scores.append(0.0)
            continue
        best_acc, m_type, score = find_best_match(acc, export_grouped[p_id], fuzzy_threshold)
        matched_accs.append(best_acc if best_acc else "")
        match_types.append(m_type)
        match_scores.append(score)

    df_sheet1["Matched_Export_Account"] = matched_accs
    df_sheet1["Match_Type"] = match_types
    df_sheet1["Match_Score"] = match_scores

    # Cảnh báo: 1 account export bị map cho nhiều dòng
    m = df_sheet1[df_sheet1["Matched_Export_Account"] != ""]
    multi = m[m.duplicated(["Profile ID", "Matched_Export_Account"], keep=False)]
    if len(multi):
        warn.add(f"{len(multi)} dòng map vào cùng một account export (trong cùng Profile)",
                 "Nên kiểm tra lại các dòng này.", data=multi, export_name="map_trung_account")
    n_not = (df_sheet1["Match_Type"] == "PROFILE_NOT_IN_EXPORT").sum()
    if n_not:
        warn.add(f"{n_not} dòng có Profile ID không có trong sheet export",
                 data=df_sheet1[df_sheet1["Match_Type"] == "PROFILE_NOT_IN_EXPORT"])

    summary = (df_sheet1["Match_Type"].value_counts().rename_axis("Match_Type").reset_index(name="Số dòng"))
    return {'ok': True, 'warnings': warn, 'result': df_sheet1, 'export': df_export, 'summary': summary}
