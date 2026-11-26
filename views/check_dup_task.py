import plotly.express as px
import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (block_title, chart_layout, download, init, need_files, page_header, remember, stem,
                     warn_tab_label, warnings_banner, warnings_panel)
from reports import check_dup_task as T

page_header(title="Check dup task", icon="difference", subtitle="Task trùng LiabilityId + Task Name có Status Date cách nhau trong khoảng thời gian ngắn",
            eyebrow="Check data")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2 = st.columns([3, 1])
    with c1:
        f_task = file_slot("dup_task", "File task", help="vd: BE_tasks_T10_completed.xlsx")
    with c2:
        hours = st.number_input("Khoảng thời gian (giờ)", min_value=1, step=1, key=init("p_dup_hours", 24))

if f_task is None:
    need_files(["File task"])

with st.spinner("Đang kiểm tra..."):
    try:
        res = T.run(load_slot(f_task), hours=hours)
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "dup")
    st.stop()

mt = res["metrics"]
block_title("2 · Kết quả")
m = st.columns(4)
m[0].metric(":material/task: Tổng task", f"{mt['total']:,}", border=True)
m[1].metric(f":material/content_copy: Dòng trùng trong {hours}h", f"{mt['dup_rows']:,}", border=True)
m[2].metric(":material/workspaces: Nhóm trùng (Liability + Task)", f"{mt['dup_groups']:,}", border=True)
m[3].metric(":material/link: Liability bị trùng", f"{mt['liabilities']:,}", border=True)
warnings_banner(res["warnings"])
remember("Check dup task", {"Dòng trùng": f"{mt['dup_rows']:,}", "Nhóm trùng": f"{mt['dup_groups']:,}"})

out_name = f"{stem(f_task[0])}_dup_{hours}h.xlsx"
tab_list, tab_stat, tab_warn, tab_exp = st.tabs([":material/difference: Danh sách trùng", ":material/insights: Thống kê", warn_tab_label(res["warnings"]),
                                                 ":material/download: Xuất file"])
with tab_list:
    df = res["df_dup_task"]
    c1, c2 = st.columns(2)
    tasks = c1.multiselect("Task Name", sorted(df["Task Name"].dropna().astype(str).unique()), placeholder="Tất cả")
    who = []
    if "Assigned To" in df.columns:
        who = c2.multiselect("Assigned To", sorted(df["Assigned To"].dropna().astype(str).unique()), placeholder="Tất cả")
    view = df
    if tasks:
        view = view[view["Task Name"].astype(str).isin(tasks)]
    if who:
        view = view[view["Assigned To"].astype(str).isin(who)]
    st.caption(f"{len(view):,} dòng")
    st.dataframe(view, hide_index=True, width="stretch", height=500)
with tab_stat:
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(res["by_task"], x="Số dòng", y="Task Name", orientation="h", text="Số dòng",
                     title="Dòng trùng theo Task Name", color_discrete_sequence=["#0284C7"])
        fig.update_yaxes(categoryorder="total ascending")
        st.plotly_chart(chart_layout(fig, 380), width="stretch")
    with c2:
        if res["by_assignee"] is not None:
            fig = px.bar(res["by_assignee"].head(20), x="Số dòng", y="Assigned To", orientation="h", text="Số dòng",
                         title="Dòng trùng theo người được giao", color_discrete_sequence=["#38BDF8"])
            fig.update_yaxes(categoryorder="total ascending")
            st.plotly_chart(chart_layout(fig, 380), width="stretch")
    st.markdown("**Các nhóm trùng nhiều nhất**")
    st.dataframe(res["groups"], hide_index=True, width="stretch", height=320)
with tab_warn:
    warnings_panel(res["warnings"], "dup")
with tab_exp:
    download(f"{out_name} ({mt['dup_rows']:,} dòng)", to_excel_bytes({"Sheet1": res["df_dup_task"]}), out_name,
             key="dup_xlsx", primary=True)
