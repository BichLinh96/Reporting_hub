import pandas as pd
import streamlit as st

from core.data_loader import file_slot, load_slot, sheet_names
from core.export import to_excel_bytes
from core.ui import (init, block_title, download, lines, need_files, page_header, remember, show_html, warn_tab_label,
                     warnings_banner, warnings_panel)
from reports import sales_daily as D
from reports.daily_render import render_daily_blocks, daily_stylers

page_header(title="Daily Sales Report", icon="today", subtitle="KPI tháng tính đến hôm qua + performance ngày làm việc gần nhất",
            eyebrow="Sales")

# ---------------- Dữ liệu đầu vào ----------------
with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2, c3 = st.columns(3)
    with c1:
        f_enroll = file_slot("daily_enroll", "Enroll (hôm nay)", help="vd: enroll 11.23.xlsx")
        f_billable = file_slot("daily_billable", "Billable (hôm nay)", help="vd: billable 11.23.xlsx")
    with c2:
        f_lst_enroll = file_slot("daily_last_enroll", "Enroll (ngày trước)", help="vd: enroll 11.22.xlsx")
        f_lst_billable = file_slot("daily_last_billable", "Billable (ngày trước)", required=False,
                                   help="Để trống: dùng file Enroll ngày trước (giống notebook gốc)")
    with c3:
        f_ref = file_slot("sales_ref", "Ref.xlsx (sheet Line & Agent)",
                          help="Dùng chung với Monthly Sales Report — upload một lần")

with st.expander(":material/tune: Tham số báo cáo", expanded=False):
    p1, p2 = st.columns(2)
    run_date = p1.date_input("Ngày chạy báo cáo", key=init("p_daily_run_date", pd.Timestamp.today().date()),
                             help="Notebook dùng ngày hôm nay. Báo cáo tính đến ngày trước đó.")
    holidays = p1.text_area("Ngày nghỉ lễ US (mỗi dòng 1 ngày, YYYY-MM-DD)", height=180,
                            key=init("p_daily_holidays", "\n".join(D.DEFAULT_HOLIDAYS)))
    vie_company = p2.text_area("Frontend Company tính là Line Vietnamese",
                               key=init("p_daily_vie_company", "\n".join(D.DEFAULT_VIE_COMPANY)))
    excluded_agents = p2.text_area("Loại agent khỏi báo cáo",
                                   key=init("p_daily_excluded", "\n".join(D.DEFAULT_EXCLUDED_AGENTS)))
    s1, s2 = p2.columns(2)
    sort_out_enroll = s1.text_area("Loại ProfileID (Enroll)", key=init("p_daily_sortout_enroll", ""),
                                   placeholder="2849791335")
    sort_out_billable = s2.text_area("Loại ProfileID (Billable)", key=init("p_daily_sortout_billable", ""),
                                     placeholder="4796545593")

required = {"Enroll (hôm nay)": f_enroll, "Billable (hôm nay)": f_billable,
            "Enroll (ngày trước)": f_lst_enroll, "Ref.xlsx": f_ref}
missing = [k for k, v in required.items() if v is None]
if missing:
    need_files(missing)

ref_sheets = sheet_names(f_ref[1])
if not {"Line", "Agent"} <= set(ref_sheets):
    st.error(f"Ref.xlsx cần có sheet **Line** và **Agent** (đang có: {', '.join(ref_sheets)})")
    st.stop()

with st.spinner("Đang xử lý..."):
    try:
        res = D.run(
            {"enroll": load_slot(f_enroll), "billable": load_slot(f_billable),
             "last_enroll": load_slot(f_lst_enroll), "last_billable": load_slot(f_lst_billable)},
            load_slot(f_ref, "Line"), load_slot(f_ref, "Agent"), pd.Timestamp(run_date),
            holidays=lines(holidays), vie_company=lines(vie_company), excluded_agents=lines(excluded_agents),
            sort_out_enroll=lines(sort_out_enroll), sort_out_billable=lines(sort_out_billable),
        )
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

# ---------------- Kết quả ----------------
perf = res["pivot_perform_agent"]
total = perf[perf.iloc[:, 0] == "Grand Total"]
tot = total.iloc[0] if len(total) else None
daily = res["pivot_daily_perform_agent"]
dtot = daily[daily.iloc[:, 0] == "Grand Total"]

block_title("2 · Tổng quan")
m = st.columns(5)
m[0].metric(":material/payments: Total Enrolled Debt", f"{tot['Total_Enrolled_Debt']:,.0f}" if tot is not None else "—", border=True)
m[1].metric(":material/how_to_reg: Count Enrolled", f"{tot['Count_enrolled']:,.0f}" if tot is not None else "—", border=True)
m[2].metric(":material/receipt_long: Total Billable", f"{tot['Total_Billable']:,.0f}" if tot is not None else "—", border=True)
m[3].metric(f":material/fiber_new: Debt mới ({res['str_date']})",
            f"{dtot['Total_Enrolled_Debt'].iloc[0]:,.0f}" if len(dtot) else "—", border=True)
m[4].metric(":material/event_available: Ngày LV còn lại", f"{res['remain_bus_day']}", border=True,
            help=f"Chia KPI pending cho {res['bus_date_to_count']} ngày (trừ 2 ngày nếu còn > 2)")

warnings_banner(res["warnings"])

remember("Daily Sales", {
    "Báo cáo đến": res["report_date"].strftime("%d/%m/%Y"),
    "Total Enrolled Debt": f"{tot['Total_Enrolled_Debt']:,.0f}" if tot is not None else "—",
    "Cảnh báo": len([w for w in res["warnings"].items if w.level != "info"]),
})

tab_rpt, tab_warn, tab_data, tab_exp = st.tabs([":material/bar_chart: Báo cáo", warn_tab_label(res["warnings"]),
                                                ":material/table_view: Dữ liệu đã xử lý", ":material/download: Xuất file"])
with tab_warn:
    warnings_panel(res["warnings"], "daily")
with tab_rpt:
    css, blocks = render_daily_blocks(res)
    st.html(css)
    for h, name in blocks:
        show_html(h, name=name)
with tab_data:
    which = st.segmented_control("Bảng", list(res["data"].keys()), default="Enroll", key="daily_data_tab")
    if which:
        st.dataframe(res["data"][which], hide_index=True, width="stretch", height=480)
with tab_exp:
    e1, e2 = st.columns(2)
    with e1:
        download("combined_dataframes.xlsx (Enroll, Billable)", to_excel_bytes(res["data"]),
                 "combined_dataframes.xlsx", key="daily_combined", primary=True)
    with e2:
        download("Bảng KPI & Daily performance", to_excel_bytes({
            "Bao cao": daily_stylers(res),
            "KPI thang (so)": res["pivot_perform_agent"], "Daily performance (so)": res["pivot_daily_perform_agent"]}),
            f"Daily KPI {res['report_date'].strftime('%m.%d.%Y')}.xlsx", key="daily_kpi")
