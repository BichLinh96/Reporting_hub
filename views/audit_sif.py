import pandas as pd
import plotly.express as px
import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (show_chart, init, block_title, download, need_files, page_header, remember, show_html, warn_tab_label,
                     warnings_banner, warnings_panel)
from reports import audit_sif as A
from reports.audit_sif import style_table

page_header(title="Audit SIF Report", icon="fact_check", subtitle="Thống kê kết quả audit SIF theo bộ phận, nhóm lỗi và negotiator",
            eyebrow="Audit SIF")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2, c3 = st.columns(3)
    with c1:
        f_audit = file_slot("audit_audit", "File Audit SIF", help="vd: AUDIT SIF Jun 2026.xlsx")
    with c2:
        f_task = file_slot("audit_task", "Task list export", help="vd: task-list-export-....xlsx")
    with c3:
        f_code = file_slot("audit_code", "Fault code", help="Fault code.xlsx — có thể giữ cố định giữa các tháng")
    t1, t2 = st.columns(2)
    title_month = t1.text_input("Tiêu đề", key=init("p_audit_title", "THỐNG KÊ KẾT QUẢ AUDIT SIF THÁNG "
                                + (pd.Timestamp.today() - pd.offsets.MonthBegin(1)).strftime("%m")))
    data_date = t2.date_input("Dữ liệu tính đến ngày", key=init("p_audit_date", pd.Timestamp.today().date()))

missing = [k for k, v in {"File Audit SIF": f_audit, "Task list": f_task, "Fault code": f_code}.items() if v is None]
if missing:
    need_files(missing)

with st.spinner("Đang xử lý..."):
    try:
        res = A.run(load_slot(f_audit), load_slot(f_task), load_slot(f_code))
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "audit")
    st.stop()

st.markdown(f"### {title_month}\n<span style='color:#64748B'>(Dữ liệu tính đến ngày "
            f"{pd.Timestamp(data_date).strftime('%d/%m/%Y')})</span>", unsafe_allow_html=True)

mt = res["metrics"]
m = st.columns(4)
m[0].metric(":material/fact_check: Account đã audit", f"{mt['accounts']:,}", border=True)
m[1].metric(":material/report: Account có lỗi", f"{mt['fault_accounts']:,}", border=True)
m[2].metric(":material/percent: Tỷ lệ account lỗi", f"{mt['fault_accounts'] / mt['accounts']:.1%}" if mt["accounts"] else "—",
            border=True)
m[3].metric(":material/bug_report: Tổng số lỗi", f"{mt['faults']:,}", border=True)

warnings_banner(res["warnings"])
remember("Audit SIF", {"Account đã audit": f"{mt['accounts']:,}", "Account có lỗi": f"{mt['fault_accounts']:,}",
                       "Tổng số lỗi": f"{mt['faults']:,}"})

from core.ui import CHART_COLORS as PALETTE, chart_layout


# Các bảng dùng chung cho web và file Excel (để file xuất ra giống hệt bảng trên web)
TBL = {
    "dept": style_table(res["fault_by_dept"], title="TỔNG SỐ LỖI THEO BỘ PHẬN"),
    "audit": style_table(res["audit_result"], title="THỐNG KÊ SỐ LƯỢNG VÀ TỶ LỆ LỖI TRÊN TỔNG SỐ ACCOUNT",
                         pct_cols=["Percentage"]),
    "breakdown": style_table(res["breakdown_fault"],
                             title="THỐNG KÊ BREAKDOWN FAULT: SỐ LỖI THEO NHÓM LỖI, TỈ LỆ CỦA TỪNG LỖI, NHÓM LỖI TRÊN TỔNG",
                             pct_cols=["Percentage of Fault", "Percentage of Group"], total_label="Grand Total"),
    "nego": style_table(res["fault_by_negotiator"],
                        title="THỐNG KÊ TỈ LỆ LỖI TRÊN TỔNG SỐ ACCOUNT ĐÃ AUDIT THEO NEGOTIATOR",
                        pct_cols=["% Fault"], total_label="Grand Total"),
    "bd_nego": style_table(res["breakdown_negotiator_fault"], title="CHI TIẾT BREAKDOWN LỖI - NEGOTIATOR",
                           total_label="Grand total"),
    "critical": style_table(res["critical_fault_counts"],
                            title="LỖI NGHIÊM TRỌNG VÀ KHÔNG NGHIÊM TRỌNG THEO NEGOTIATOR", total_label="Grand Total"),
}

tab_all, tab_nego, tab_warn, tab_exp = st.tabs([":material/bar_chart: Tổng quan lỗi", ":material/person: Negotiator", warn_tab_label(res["warnings"]),
                                               ":material/download: Xuất file"])
with tab_warn:
    warnings_panel(res["warnings"], "audit")

with tab_all:
    c1, c2 = st.columns([3, 2])
    with c1:
        show_html(TBL["dept"].to_html())
        show_html(TBL["audit"].to_html())
    with c2:
        plot = res["audit_result_plot"]
        fig = px.pie(plot, names="Category", values="Count", hole=0.45,
                     color="Category", color_discrete_map={"Fault": "#F59E0B", "No Fault": "#0284C7"},
                     title="AUDIT RESULT: Tỷ lệ account có lỗi")
        fig.update_traces(textinfo="percent+label", pull=[0.06, 0])
        show_chart(chart_layout(fig, 340))

    show_html(TBL["breakdown"].to_html())

    bd = res["breakdown_chart"].sort_values(by=["Count of Fault", "Group of fault", "Fault"], ascending=[False, True, True])
    fig = px.bar(bd, x="Fault", y="Count of Fault", color="Group of fault", text="Count of Fault",
                 color_discrete_sequence=PALETTE, title="THỐNG KÊ LỖI THEO NHÓM LỖI")
    fig.update_layout(xaxis_title="Lỗi cụ thể", yaxis_title="Số lượng lỗi", xaxis_tickangle=-45)
    fig.update_xaxes(categoryorder="array", categoryarray=bd["Fault"].tolist())
    show_chart(chart_layout(fig, 480))

with tab_nego:
    show_html(TBL["nego"].to_html())
    c1, c2 = st.columns(2)
    with c1:
        d = res["fault_by_negotiator_plot"]
        fig = px.bar(d, x="Negotiator", y="% Fault", text=d["% Fault"].map(lambda v: f"{v:.1f}%"),
                     color="% Fault", color_continuous_scale=["#BAE6FD", "#0369A1"],
                     title="TỈ LỆ LỖI TRÊN TỔNG SỐ ACCOUNT ĐÃ AUDIT")
        fig.update_layout(coloraxis_showscale=False, xaxis_tickangle=-45)
        show_chart(chart_layout(fig))
    with c2:
        d = res["fault_count_by_nego"]
        fig = px.bar(d, x="Count of fault", y="Negotiator", orientation="h", text="Count of fault",
                     color_discrete_sequence=["#0EA5E9"], title="SỐ LỖI THEO NEGOTIATOR")
        fig.update_yaxes(categoryorder="total ascending")
        show_chart(chart_layout(fig))

    c1, c2 = st.columns(2)
    with c1:
        show_html(TBL["bd_nego"].to_html())
    with c2:
        show_html(TBL["critical"].to_html())

with tab_exp:
    e1, e2 = st.columns(2)
    with e1:
        download("Data_fault.xlsx", to_excel_bytes({"Sheet1": res["data_fault"]}), "Data_fault.xlsx",
                 key="audit_data", primary=True)
    with e2:
        download("Các bảng thống kê", to_excel_bytes({
            "Theo bo phan": TBL["dept"], "Audit result": TBL["audit"], "Breakdown fault": TBL["breakdown"],
            "Theo negotiator": TBL["nego"], "Breakdown nego": TBL["bd_nego"], "Critical": TBL["critical"],
        }), "Audit_SIF_tables.xlsx", key="audit_tables")
    st.dataframe(res["data_fault"].astype(str), hide_index=True, width="stretch", height=420)
