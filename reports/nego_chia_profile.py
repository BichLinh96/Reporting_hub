"""Chia Profile — logic từ ChiaProfile_new.ipynb.

Báo cáo total profile & original balance đã chia cho từng negotiator.
"""
from __future__ import annotations

import pandas as pd

from reports.compat import to_str
from reports.warnings import WarningLog

DEFAULT_TEST_IDS = ["3299361973", "8822449635", "1621969682"]
DEFAULT_THRESHOLD = 2500
LEVEL_ORDER = ['LEVEL 4', 'LEVEL 3', 'LEVEL 2', 'LINE EN 2', 'LEVEL 1', 'LINE EN 1', '2 – PROBATION',
               '1 – PROBATION', ' ', 'TEAM LEAD', 'Grand Total']


def run(df_account: pd.DataFrame, df_agent: pd.DataFrame, df_profile: pd.DataFrame,
        today: pd.Timestamp | None = None, test_ids=DEFAULT_TEST_IDS, threshold: int = DEFAULT_THRESHOLD,
        level_order=LEVEL_ORDER) -> dict:
    warn = WarningLog()
    today = pd.Timestamp(today if today is not None else pd.Timestamp.today()).normalize()

    df_account = df_account.copy()
    df_profile = df_profile.copy()

    # Chuẩn hoá tên cột
    df_account.columns = df_account.columns.str.strip().str.replace(' ', '')
    need = ['ProfileId', 'Negotiator', 'OriginalBalance', 'LiabilityId', 'Affiliate']
    missing = [c for c in need if c not in df_account.columns]
    if missing:
        warn.add("File account thiếu cột: " + ", ".join(missing), level="error")
    for c in ['AGENT', 'Level']:
        if c not in df_agent.columns:
            warn.add(f"File NEGO AGENT thiếu cột '{c}'", level="error")
    for c in ['ProfileId', 'EnrolledDate']:
        if c not in df_profile.columns:
            warn.add(f"File enrolled date thiếu cột '{c}'", level="error")
    if len(warn):
        return {'ok': False, 'warnings': warn}

    df_account = df_account[~df_account['ProfileId'].isin(list(test_ids))]

    # ---- WARNING: profile vi phạm ----
    invalid_profile_ids = (df_account.groupby("ProfileId")["Negotiator"].nunique().loc[lambda x: x > 1].index)
    valid_agents = set(df_agent['AGENT'].dropna().unique())
    invalid_negotiator_mask = ~df_account['Negotiator'].isin(valid_agents)
    null_negotiator_mask = df_account['Negotiator'].isna() | (to_str(df_account['Negotiator']).str.strip() == '')
    df_warning = (df_account[df_account["ProfileId"].isin(invalid_profile_ids) | invalid_negotiator_mask
                             | null_negotiator_mask].sort_values(["ProfileId", "Negotiator"]))
    warning_count = len(df_warning['ProfileId'].unique())
    if warning_count:
        warn.add(f"WARNING: Có {warning_count:,} Profile vi phạm (Nhiều Negotiator, Negotiator ngoài danh sách "
                 f"Agent, hoặc rỗng/null)", data=df_warning[['ProfileId', 'Negotiator', 'OriginalBalance']],
                 level="error", export_name="profile_vi_pham")

    # ---- Enrolled date & NewProfile ----
    df_profile['EnrolledDate'] = pd.to_datetime(df_profile['EnrolledDate'], errors='coerce').dt.normalize()
    df_account['ProfileId'] = to_str(df_account['ProfileId']).str.strip()
    df_profile['ProfileId'] = to_str(df_profile['ProfileId']).str.strip()
    df_account = df_account.drop(columns=['EnrolledDate'], errors='ignore')
    df_account = pd.merge(left=df_account, right=df_profile[['ProfileId', 'EnrolledDate']], on='ProfileId', how='left')
    df_account['EnrolledDate'] = pd.to_datetime(df_account['EnrolledDate'], errors='coerce').dt.normalize()

    two_months_ago = today - pd.DateOffset(months=2, days=1)
    df_account['NewProfile'] = (df_account['EnrolledDate'] > two_months_ago).astype(int)

    no_enroll = df_account.loc[df_account['EnrolledDate'].isna(), 'ProfileId'].unique()
    if len(no_enroll):
        warn.add(f"{len(no_enroll):,} Profile không tìm thấy EnrolledDate trong file enrolled date",
                 "Các profile này được tính là không phải New Profile.",
                 data=pd.DataFrame({'ProfileId': no_enroll}))

    # ---- Level ----
    df_account = df_account.drop(columns=['AGENT', 'Level'], errors='ignore')
    df_account = pd.merge(left=df_account, right=df_agent[['AGENT', 'Level']], left_on='Negotiator',
                          right_on='AGENT', how='left')

    df_account['PROFILE AFFILIATE'] = df_account['Affiliate'].astype(int)
    df_account['PROFILE VIET'] = (~df_account['Affiliate']).astype(int)

    # ---- Summary profiles ----
    df_summary_profiles = df_account.groupby(['Level', 'AGENT']).agg(TOTAL_PROFILES=('ProfileId', 'nunique'))
    new_profiles = (df_account[df_account['NewProfile'] == 1].groupby(['Level', 'AGENT'])['ProfileId']
                    .nunique().rename('TOTAL_NEW_PROFILES'))
    df_summary_profiles = df_summary_profiles.join(new_profiles, how='left').fillna({'TOTAL_NEW_PROFILES': 0})
    aff_profiles = (df_account[df_account['PROFILE AFFILIATE'] == 1].groupby(['Level', 'AGENT'])['ProfileId']
                    .nunique().rename('PROFILE_AFFILIATE'))
    Viet_profiles = (df_account[df_account['PROFILE VIET'] == 1].groupby(['Level', 'AGENT'])['ProfileId']
                     .nunique().rename('PROFILE_VIET'))
    df_summary_profiles = df_summary_profiles.join(aff_profiles, how='left').fillna({'PROFILE_AFFILIATE': 0})
    df_summary_profiles = (df_summary_profiles.join(Viet_profiles, how='left').fillna({'PROFILE_VIET': 0})
                           .reset_index())

    # ---- Summary accounts ----
    df_summary_accounts = df_account.groupby(['Level', 'AGENT']).agg(
        TOTAL_ACCOUNTS=('LiabilityId', 'count'),
        TOTAL_OB=('OriginalBalance', 'sum'),
        TOTAL_NEW_OB=('OriginalBalance', lambda x: x[df_account.loc[x.index, 'NewProfile'] == 1].sum()),
        AVG_OB=('OriginalBalance', 'mean'),
        ACC_LT_THRES=('OriginalBalance', lambda x: (x < threshold).sum()),
    ).reset_index()

    df_summary = pd.merge(df_summary_profiles, df_summary_accounts, on=['Level', 'AGENT'], how='left')

    grand_total = pd.DataFrame({
        'Level': ['Grand Total'], 'AGENT': [''],
        'TOTAL_PROFILES': [df_summary['TOTAL_PROFILES'].sum()],
        'TOTAL_NEW_PROFILES': [df_summary['TOTAL_NEW_PROFILES'].sum()],
        'PROFILE_AFFILIATE': [df_summary['PROFILE_AFFILIATE'].sum()],
        'PROFILE_VIET': [df_summary['PROFILE_VIET'].sum()],
        'TOTAL_ACCOUNTS': [df_summary['TOTAL_ACCOUNTS'].sum()],
        'TOTAL_OB': [df_summary['TOTAL_OB'].sum()],
        'TOTAL_NEW_OB': [df_summary['TOTAL_NEW_OB'].sum()],
        'AVG_OB': df_summary['TOTAL_OB'].sum() / df_summary['TOTAL_ACCOUNTS'].sum(),
        'ACC_LT_THRES': df_summary['ACC_LT_THRES'].sum(),
    })
    df_summary = pd.concat([df_summary, grand_total], ignore_index=True)
    df_summary.rename(columns={'ACC_LT_THRES': f'ACC <{threshold}'}, inplace=True)

    level_order = [lv for lv in level_order if lv != 'Grand Total']
    unknown_levels = sorted(set(df_summary['Level'].dropna()) - set(level_order) - {'Grand Total'}, key=str)
    if unknown_levels:
        warn.add("Level không có trong thứ tự sắp xếp: " + ", ".join(map(str, unknown_levels)),
                 "Đã xếp các dòng này ngay trước Grand Total. Thêm Level vào danh sách thứ tự (⚙️ Tham số) "
                 "để đặt đúng vị trí.")
    # Notebook gốc: level ngoài danh sách bị đổi thành NaN và rơi xuống dưới Grand Total -> sửa:
    # giữ nguyên tên level và xếp trước Grand Total.
    categories = list(level_order) + [lv for lv in unknown_levels] + ['Grand Total']
    df_summary['Level'] = pd.Categorical(df_summary['Level'], categories=categories, ordered=True)
    df_summary_sorted = df_summary.sort_values('Level').reset_index(drop=True)

    # ---- Dup trong file enrolled date ----
    dup = df_profile[df_profile.duplicated(subset=['ProfileId'], keep=False)]
    if not dup.empty:
        warn.add(f"ProfileId(s) with duplicate entries in df_profile: {dup['ProfileId'].nunique():,}",
                 data=dup.sort_values(by='ProfileId'), export_name="duplicate_enrolled_date")

    return {
        'ok': True,
        'warnings': warn,
        'summary': df_summary_sorted,
        'threshold': threshold,
        'df_warning': df_warning,
        'df_account': df_account,
        'today': today,
    }


# ===================== FORMAT (chép từ notebook) =====================
def highlight_grand_total_row(row):
    is_total = row['Level'] == 'Grand Total'
    style = ('background-color: #D9E2F3; color: #1F3864; font-weight: 700; border-top: 2px solid #1F3864;')
    return [style if is_total else '' for _ in row.index]


def highlight_top_bottom_n(df_data, n=3, columns_to_apply=None):
    if columns_to_apply is None:
        columns_to_apply = ['Total Profiles', 'Total Accounts', 'Total OB', 'New OB']
    style_df = pd.DataFrame('', index=df_data.index, columns=df_data.columns)
    grand_total_row_idx = df_data[df_data['Level'] == 'Grand Total'].index
    teamlead_row_idx = df_data[df_data['Level'] == 'TEAM LEAD'].index
    excluded_idx = grand_total_row_idx.union(teamlead_row_idx)
    GOOD = 'background-color: #C6EFCE; color: #006100; font-weight: 600;'
    BAD = 'background-color: #FFC7CE; color: #9C0006; font-weight: 600;'
    for col_name in columns_to_apply:
        if col_name not in df_data.columns:
            continue
        s = df_data[col_name]
        temp_s = s.drop(excluded_idx, errors='ignore')
        if len(temp_s) == 0:
            continue
        elif len(temp_s) <= n:
            top_n_indices = temp_s.index
            bottom_n_indices = temp_s.index
        else:
            top_n_indices = temp_s.nlargest(n).index
            bottom_n_indices = temp_s.nsmallest(n).index
        for idx in df_data.index:
            if idx in excluded_idx:
                continue
            if idx in top_n_indices:
                style_df.loc[idx, col_name] = GOOD
            elif idx in bottom_n_indices:
                style_df.loc[idx, col_name] = BAD
    return style_df


def styled_summary(df_summary_sorted, threshold):
    rename_map = {
        'Level': 'Level', 'AGENT': 'Agent', 'TOTAL_PROFILES': 'Total Profiles', 'TOTAL_NEW_PROFILES': 'New Profiles',
        'PROFILE_AFFILIATE': 'Affiliate', 'PROFILE_VIET': 'Viet', 'TOTAL_ACCOUNTS': 'Total Accounts',
        'TOTAL_OB': 'Total OB', 'TOTAL_NEW_OB': 'New OB', 'AVG_OB': 'Avg OB', f'ACC <{threshold}': f'Acc < {threshold}',
    }
    df_display = df_summary_sorted.rename(columns=rename_map)
    text_cols = ['Level', 'Agent']
    numeric_cols = [c for c in df_display.columns if c not in text_cols]
    format_dict = {c: "{:,.0f}" for c in numeric_cols}
    return (
        df_display.style.hide(axis="index")
        .apply(highlight_grand_total_row, axis=1)
        .apply(highlight_top_bottom_n, n=3, axis=None)
        .set_table_styles([
            {'selector': '', 'props': [('border-collapse', 'separate'), ('border-spacing', '0'), ('width', '100%'),
                                       ('font-family', "'Segoe UI', Calibri, Arial, sans-serif"),
                                       ('font-size', '13px')]},
            {'selector': 'thead th', 'props': [('background-color', '#1F3864'), ('color', '#FFFFFF'),
                                               ('font-weight', '600'), ('text-transform', 'uppercase'),
                                               ('letter-spacing', '0.4px'), ('font-size', '11.5px'),
                                               ('text-align', 'center'), ('padding', '10px 12px'), ('border', 'none')]},
            {'selector': 'tbody td', 'props': [('padding', '7px 12px'), ('border-bottom', '1px solid #E4E9F2'),
                                               ('border-right', 'none')]},
            {'selector': 'tbody tr:nth-of-type(even)', 'props': [('background-color', '#F6F8FC')]},
            {'selector': 'tbody tr:hover', 'props': [('background-color', '#EAF1FB')]},
            {'selector': 'tbody tr:last-child td', 'props': [('border-bottom', 'none')]},
        ])
        .set_properties(subset=text_cols, **{'text-align': 'left'})
        .set_properties(subset=numeric_cols, **{'text-align': 'right'})
        .format(format_dict)
    )


def render_html(res) -> str:
    styled_df = styled_summary(res['summary'], res['threshold'])
    return f"""
<div style="font-family: 'Segoe UI', Calibri, Arial, sans-serif; max-width: 1150px; margin: 0 auto;">
    <div style="background: linear-gradient(135deg, #1F3864 0%, #2E5395 100%); color: #FFFFFF; padding: 16px 20px;
        border-radius: 10px 10px 0 0; box-shadow: 0 2px 6px rgba(0,0,0,0.15);">
        <div style="font-size: 15px; font-weight: 700; letter-spacing: 0.3px;">
            BÁO CÁO TOTAL PROFILE VÀ ORIGINAL BALANCE ĐÃ ĐƯỢC CHIA ĐẾN HIỆN TẠI CHO TỪNG NEGOTIATOR
        </div>
        <div style="font-size: 12.5px; font-weight: 400; opacity: 0.85; margin-top: 4px; font-style: italic;">
            * Đã loại các account In term settle và Settled
        </div>
    </div>
    <div style="background-color: #FFFFFF; border: 1px solid #D9E2F3; border-top: none; border-radius: 0 0 10px 10px;
        overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.08); padding: 6px;">
        {styled_df.to_html()}
    </div>
    <div style="display: flex; gap: 18px; margin-top: 10px; font-size: 11.5px; color: #555555;">
        <span><span style="display:inline-block;width:10px;height:10px;background:#C6EFCE;border-radius:2px;margin-right:4px;"></span>Top 3</span>
        <span><span style="display:inline-block;width:10px;height:10px;background:#FFC7CE;border-radius:2px;margin-right:4px;"></span>Bottom 3</span>
        <span><span style="display:inline-block;width:10px;height:10px;background:#D9E2F3;border-radius:2px;margin-right:4px;"></span>Grand Total</span>
    </div>
</div>
"""
