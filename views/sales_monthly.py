import pandas as pd
import streamlit as st

from core.data_loader import file_slot, load_slot, sheet_names
from core.export import to_excel_bytes
from core.ui import (init, block_title, download, need_files, page_header, remember, show_html, warn_tab_label,
                     warnings_banner, warnings_panel)
from reports import sales_monthly as M
from reports.monthly_render import export_report_excel, render_blocks, with_targets

page_header(title="Monthly Sales Report", icon="calendar_month", subtitle="Enroll · Performance · First draft clear · Cancel", eyebrow="Sales")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2, c3 = st.columns(3)
    with c1:
        f_enroll = file_slot("monthly_enroll", "Enroll", help="vd: enroll 10.22.xlsx")
        f_billable = file_slot("monthly_billable", "Billable", help="vd: billable 10.22.xlsx")
    with c2:
        f_draft = file_slot("monthly_1stdraft", "First Draft Cleared", required=False,
                            help="vd: First_Draft_Cleared_102026.xlsx — để trống thì bảng liên quan rỗng")
        f_cancel = file_slot("monthly_cancel", "Cancelled", required=False,
                             help="vd: Cancelled_102026.xlsx — để trống thì bảng liên quan rỗng")
    with c3:
        f_ref = file_slot("sales_ref", "Ref.xlsx (sheet Line & Agent)",
                          help="Dùng chung với Daily Sales Report — upload một lần")
        month_end = st.date_input("Tháng báo cáo (ngày cuối tháng)",
                                  key=init("p_monthly_month_end", M.default_month_end().date()),
                                  help="Dùng cho tiêu đề và cảnh báo status thay đổi sau cuối tháng")

with st.expander("Target phần Performance (Line Tiếng Việt)", icon=":material/flag:", expanded=True):
    t1, t2, t3 = st.columns([2, 2, 3])
    target_debt = t1.number_input("Target debt", min_value=0, step=100_000, format="%d",
                                  key=init("p_monthly_target_debt", 0),
                                  help="Tổng Enrolled Debt mục tiêu của tháng. Để 0 = chưa đặt target (ô để trống).")
    target_convert = t2.number_input("Target convert (%)", min_value=0.0, max_value=100.0, step=1.0, format="%.1f",
                                     key=init("p_monthly_target_convert", 0.0),
                                     help="Tỉ lệ convert mục tiêu (Count enrolled / Total billable). Để 0 = chưa đặt.")
    t3.caption("Khi nhập target, 2 ô hồng dưới bảng **Performance theo Agent** được điền tự động:  \n"
               "• Tỷ lệ đạt target về debt = Total Enrolled Debt (Grand Total) ÷ Target debt  \n"
               "• Tỷ lệ đạt target về convert = Tỉ lệ convert (Grand Total) ÷ Target convert")

required = {"Enroll": f_enroll, "Billable": f_billable, "Ref.xlsx": f_ref}
missing = [k for k, v in required.items() if v is None]
if missing:
    need_files(missing)

ref_sheets = sheet_names(f_ref[1])
if not {"Line", "Agent"} <= set(ref_sheets):
    st.error(f"Ref.xlsx cần có sheet **Line** và **Agent** (đang có: {', '.join(ref_sheets)})")
    st.stop()

month_end = pd.Timestamp(month_end)
with st.spinner("Đang xử lý..."):
    try:
        res = M.run({"enroll": load_slot(f_enroll), "billable": load_slot(f_billable),
                     "1stDraft": load_slot(f_draft), "cancel": load_slot(f_cancel)},
                    load_slot(f_ref, "Line"), load_slot(f_ref, "Agent"), month_end)
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

table_config, tgt = with_targets(res["pivots"]["perform_agent"], target_debt or None,
                                 (target_convert / 100) if target_convert else None)

# ---------------- Tổng quan ----------------
el = res["pivots"]["enroll_enrolled_line"]
pa = res["pivots"]["perform_agent"]
gt = el[el.iloc[:, 0] == "Grand Total"]
pgt = pa[pa.iloc[:, 0] == "Grand Total"]

block_title(f"2 · Tổng quan tháng {month_end.strftime('%m.%Y')}")
m = st.columns(5)
m[0].metric(":material/payments: Total Enrolled Debt", f"{gt['Total_Enrolled_Debt'].iloc[0]:,.0f}" if len(gt) else "—", border=True)
m[1].metric(":material/how_to_reg: Enrolled (count)", f"{gt['Count'].iloc[0]:,.0f}" if len(gt) else "—", border=True)
m[2].metric(":material/receipt_long: Billable (Line VN)", f"{pgt['Total_Billable'].iloc[0]:,.0f}" if len(pgt) else "—", border=True)
m[3].metric(":material/percent: Tỉ lệ convert (VN)", f"{pgt['Tỉ lệ convert'].iloc[0]:.0%}" if len(pgt) else "—", border=True)
m[4].metric(":material/cancel: Cancelled", f"{len(res['data']['Cancel']):,}", border=True)
if tgt["debt"] is not None or tgt["convert"] is not None:
    t = st.columns(5)
    if tgt["debt"] is not None:
        t[0].metric(":material/flag: Đạt target debt", f"{tgt['debt']:.1%}", border=True,
                    help=f"{tgt['actual_debt']:,.0f} / {target_debt:,.0f}")
    if tgt["convert"] is not None:
        t[1].metric(":material/flag: Đạt target convert", f"{tgt['convert']:.1%}", border=True,
                    help=f"{tgt['actual_convert']:.1%} / {target_convert:.1f}%")

warnings_banner(res["warnings"])

remember("Monthly Sales", {
    "Tháng": month_end.strftime("%m.%Y"),
    "Total Enrolled Debt": f"{gt['Total_Enrolled_Debt'].iloc[0]:,.0f}" if len(gt) else "—",
    "Cảnh báo": len([w for w in res["warnings"].items if w.level != "info"]),
})

sections = list(res["report_sections"].keys())
tab_rpt, tab_warn, tab_data, tab_exp = st.tabs([":material/bar_chart: Báo cáo", warn_tab_label(res["warnings"]),
                                                ":material/table_view: Dữ liệu đã xử lý", ":material/download: Xuất file"])
with tab_warn:
    warnings_panel(res["warnings"], "monthly")
with tab_rpt:
    view = st.segmented_control("Phần", ["Tất cả"] + sections, default="Tất cả", key="monthly_section")
    chosen = res["report_sections"] if view in (None, "Tất cả") else {view: res["report_sections"][view]}
    for kind, h, name in render_blocks(chosen, month_end, table_config):
        if kind == "section":
            st.html(h)                       # thanh tên phần (chữ trắng trên nền màu)
        elif kind == "title":
            show_html(h, capture=False)
        else:
            show_html(h, name=name)          # mỗi bảng một nút chụp ảnh
with tab_data:
    which = st.segmented_control("Bảng", list(res["data"].keys()), default="Enroll", key="monthly_data_tab")
    if which:
        st.dataframe(res["data"][which], hide_index=True, width="stretch", height=480)
with tab_exp:
    e1, e2, e3 = st.columns(3)
    with e1:
        download("Sales report (định dạng đầy đủ)", export_report_excel(res["report_sections"], table_config=table_config),
                 f"Sales report {month_end.strftime('%m.%Y')}.xlsx", key="monthly_report", primary=True)
    with e2:
        download("combined_dataframes.xlsx", to_excel_bytes(res["data"]), "combined_dataframes.xlsx",
                 key="monthly_combined")
    with e3:
        download(f"need_fix_status.xlsx ({len(res['need_fix_status'])} dòng)",
                 to_excel_bytes({"Sheet1": res["need_fix_status"]}), "need_fix_status.xlsx", key="monthly_nfs")
