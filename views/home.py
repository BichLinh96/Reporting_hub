import streamlit as st

from core.data_loader import clear_all_files
from core.ui import SECTION_COLORS, block_title, icon_badge, ms, page_header

page_header(title="Reporting Hub", icon="space_dashboard", subtitle="Upload file → xem báo cáo → tải Excel. Chọn báo cáo trên thanh menu phía trên.",
            eyebrow="Dashboard")

SECTIONS = {
    "Dashboard": [
        ("filter_alt", "Sales Funnel Dashboard", "views/sales_funnel.py",
         "Phễu Lead → Report → Enrolled → WC, hiệu quả Billable, theo Vendor.", ["Marketing report"]),
    ],
    "Sales": [
        ("today", "Daily Sales Report", "views/sales_daily.py", "KPI tháng tới hôm qua và performance ngày gần nhất.",
         ["Enroll ×2", "Billable", "Ref.xlsx"]),
        ("calendar_month", "Monthly Sales Report", "views/sales_monthly.py", "Enroll, Performance, First draft, Cancel.",
         ["Enroll", "Billable", "1st Draft", "Cancelled", "Ref.xlsx"]),
    ],
    "Nego": [
        ("target", "KPI Negotiator", "views/nego_kpi.py", "Thực đạt KPI tháng, daily, KPI MIN, OB matrix.",
         ["Export CSV", "NEGO AGENT"]),
        ("groups", "Chia Profile", "views/nego_chia_profile.py", "Profile & OB đã chia cho từng negotiator.",
         ["Export CSV", "NEGO AGENT", "Enrolled date"]),
    ],
    "Audit SIF": [
        ("fact_check", "Audit SIF Report", "views/audit_sif.py", "Lỗi theo bộ phận, nhóm lỗi, negotiator.",
         ["Audit SIF", "Task list", "Fault code"]),
    ],
    "Check data": [
        ("cloud_done", "Check upload SIF", "views/check_sif.py", "Chưa upload SIF, SIF cũ, free-SIF.",
         ["SettlementAccountList", "Export CSV"]),
        ("difference", "Check dup task", "views/check_dup_task.py", "Task trùng Liability + Task Name trong 24h.",
         ["BE tasks"]),
        # ("join_inner", "Map scrub account", "views/map_scrub.py", "Đối soát số account giữa 2 sheet.",
        #  ["Sheet1 + export"]),
        ("manage_search", "Check unmapped account", "views/unmapped_check.py",
         "Tải dữ liệu mới lên Google Sheet & chạy check unmapped trên Sheet.", ["Google Sheet"]),
    ],
}

block_title("Báo cáo")
cards = [(section, *r) for section, reports in SECTIONS.items() for r in reports]
for i in range(0, len(cards), 4):
    cols = st.columns(4)
    for col, (section, icon, title, path, desc, inputs) in zip(cols, cards[i:i + 4]):
        with col:
            chips = "".join(f"<span class='chip'>{x}</span>" for x in inputs)
            accent, tint = SECTION_COLORS.get(section, SECTION_COLORS["Dashboard"])
            st.html(f"<div class='rcard' style='--accent:{accent};--tint:{tint}'><span class='tag'>{section}</span>"
                    f"{icon_badge(icon, accent)}"
                    f"<h3>{title}</h3><p>{desc}</p>{chips}</div>")
            st.page_link(path, label=f"Mở {title}", icon=":material/arrow_forward:")

summaries = st.session_state.get("_summaries", {})
files = st.session_state.get("_files", {})

st.write("")
c1, c2 = st.columns([3, 2])
with c1:
    block_title("Kết quả trong phiên làm việc này")
    if not summaries:
        st.caption("Chưa chạy báo cáo nào. Kết quả chính của mỗi báo cáo sẽ hiện ở đây sau khi bạn chạy.")
    for name, s in summaries.items():
        with st.container(border=True):
            st.markdown(f"**{name}**")
            mc = st.columns(len(s))
            for m, (k, v) in zip(mc, s.items()):
                m.metric(k, v)
with c2:
    block_title("File đang dùng")
    if not files:
        st.caption("Chưa có file nào được upload.")
    else:
        for slot, (name, data) in files.items():
            st.markdown(f"<div class='slot-file' style='margin-bottom:6px'>{ms('description', 17)} {name} "
                        f"<span>· {slot}</span></div>", unsafe_allow_html=True)
        if st.button("Xoá tất cả file đã upload", icon=":material/delete_sweep:", width="stretch"):
            clear_all_files()
            st.session_state.pop("_summaries", None)
            st.rerun()
    st.caption("File chỉ nằm trong bộ nhớ phiên làm việc, không lưu xuống ổ đĩa; đóng tab là mất.")

import pandas as _pd  # noqa: E402
st.caption(f"Phiên bản app: {st.session_state.get('_app_version', '?')} · pandas {_pd.__version__} · streamlit {st.__version__} - Copyright © 2026 by LL-Audit, All rights reserved.")
