import pandas as pd
import plotly.express as px
import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (show_chart, block_title, chart_layout, download, init, lines, need_files, page_header, remember, show_html,
                     warn_tab_label, warnings_banner, warnings_panel)
from reports import nego_chia_profile as CP

page_header(title="Chia Profile", icon="groups", subtitle="Total profile & original balance đã chia cho từng negotiator", eyebrow="Nego")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2, c3 = st.columns(3)
    with c1:
        f_acc = file_slot("chia_account", "Export account", help="vd: export (72).csv")
    with c2:
        f_agent = file_slot("nego_agent", "NEGO AGENT.xlsx", help="Cột AGENT, Level — dùng chung với KPI Negotiator")
    with c3:
        f_prof = file_slot("chia_enrolled", "Enrolled date data", help="vd: enrolled date data.xlsx (ProfileId, EnrolledDate)")

with st.expander(":material/tune: Tham số", expanded=False):
    p1, p2, p3 = st.columns(3)
    today = p1.date_input("Ngày hiện tại (tính New Profile)", key=init("p_chia_today", pd.Timestamp.today().date()),
                          help="New Profile = EnrolledDate trong 2 tháng (+1 ngày) gần nhất tính tới ngày này")
    threshold = p1.number_input("Ngưỡng account nhỏ (OB <)", step=100, key=init("p_chia_threshold", CP.DEFAULT_THRESHOLD))
    test_ids = p2.text_area("ProfileId test (loại khỏi báo cáo)", height=140,
                            key=init("p_chia_test", "\n".join(CP.DEFAULT_TEST_IDS)))
    level_order = p3.text_area("Thứ tự Level", height=140, key=init("p_chia_levels", "\n".join(
        [lv if lv.strip() else "(khoảng trắng)" for lv in CP.LEVEL_ORDER])))

missing = [k for k, v in {"Export account": f_acc, "NEGO AGENT.xlsx": f_agent, "Enrolled date": f_prof}.items() if v is None]
if missing:
    need_files(missing)

levels = [" " if lv == "(khoảng trắng)" else lv for lv in lines(level_order)]
if "Grand Total" not in levels:
    levels.append("Grand Total")

with st.spinner("Đang xử lý..."):
    try:
        res = CP.run(load_slot(f_acc), load_slot(f_agent), load_slot(f_prof), today=pd.Timestamp(today),
                     test_ids=lines(test_ids), threshold=int(threshold), level_order=levels)
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "chia")
    st.stop()

s = res["summary"]
gt = s[s["Level"] == "Grand Total"].iloc[0]
block_title("2 · Tổng quan")
m = st.columns(5)
m[0].metric(":material/groups: Total Profiles", f"{gt['TOTAL_PROFILES']:,.0f}", border=True)
m[1].metric(":material/person_add: New Profiles", f"{gt['TOTAL_NEW_PROFILES']:,.0f}", border=True)
m[2].metric(":material/account_balance_wallet: Total Accounts", f"{gt['TOTAL_ACCOUNTS']:,.0f}", border=True)
m[3].metric(":material/payments: Total OB", f"{gt['TOTAL_OB']:,.0f}", border=True)
m[4].metric(f":material/low_priority: Account < {res['threshold']:,}", f"{gt[f'ACC <{res['threshold']}']:,.0f}", border=True)

warnings_banner(res["warnings"])
remember("Chia Profile", {"Total Profiles": f"{gt['TOTAL_PROFILES']:,.0f}", "Total OB": f"{gt['TOTAL_OB']:,.0f}"})

tab_rpt, tab_chart, tab_warn, tab_data, tab_exp = st.tabs(
    [":material/bar_chart: Báo cáo", ":material/insights: Biểu đồ", warn_tab_label(res["warnings"]), ":material/table_view: Dữ liệu", ":material/download: Xuất file"])
with tab_rpt:
    show_html(CP.render_html(res), name=f"Chia profile {res['today']:%m-%d-%Y}")
with tab_chart:
    d = s[s["Level"] != "Grand Total"].copy()
    d["Old OB"] = d["TOTAL_OB"] - d["TOTAL_NEW_OB"]
    long = d.melt(id_vars=["AGENT", "Level"], value_vars=["TOTAL_NEW_OB", "Old OB"], var_name="Loại", value_name="OB")
    long["Loại"] = long["Loại"].map({"TOTAL_NEW_OB": "New OB", "Old OB": "OB cũ"})
    fig = px.bar(long, x="AGENT", y="OB", color="Loại", title="Original Balance theo negotiator (New vs cũ)",
                 color_discrete_map={"New OB": "#0284C7", "OB cũ": "#BAE6FD"})
    fig.update_layout(xaxis_title="", yaxis_title="", barmode="stack")
    show_chart(chart_layout(fig, 420))
    fig = px.bar(d, x="AGENT", y=["PROFILE_VIET", "PROFILE_AFFILIATE"], title="Số profile Viet / Affiliate",
                 barmode="group", color_discrete_sequence=["#0369A1", "#38BDF8"])
    fig.update_layout(xaxis_title="", yaxis_title="")
    show_chart(chart_layout(fig, 360))
with tab_warn:
    warnings_panel(res["warnings"], "chia")
with tab_data:
    st.dataframe(res["df_account"], hide_index=True, width="stretch", height=480)
with tab_exp:
    e1, e2 = st.columns(2)
    with e1:
        download("Báo cáo chia profile (có màu)",
                 to_excel_bytes({"Chia profile": CP.styled_summary(res["summary"], res["threshold"])}),
                 f"Chia profile {res['today'].strftime('%m-%d-%Y')}.xlsx", key="chia_xlsx", primary=True)
    with e2:
        download("Dữ liệu account đã xử lý", to_excel_bytes({"Account": res["df_account"]}),
                 "chia_profile_data.xlsx", key="chia_data")
