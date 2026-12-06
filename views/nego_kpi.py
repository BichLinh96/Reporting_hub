import pandas as pd
import plotly.express as px
import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (show_chart, block_title, chart_layout, download, init, lines, need_files, page_header, remember, show_html,
                     warn_tab_label, warnings_banner, warnings_panel)
from reports import nego_kpi as K

page_header(title="KPI Negotiator", icon="target", subtitle="Thực đạt KPI tháng, daily performance, KPI MIN, daily OB matrix và hit tiers", eyebrow="Nego")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2, c3 = st.columns([2, 2, 2])
    with c1:
        f_data = file_slot("nego_kpi_export", "Export account (settlement)", help="vd: export (60).csv")
    with c2:
        f_agent = file_slot("nego_agent", "NEGO AGENT.xlsx",
                            help="Cột AGENT, Level, Status, KPI THỬ THÁCH, KPI MIN — dùng chung với Chia Profile")
    with c3:
        today = st.date_input("Tính đến ngày", key=init("p_kpi_today", (pd.Timestamp.today() - pd.Timedelta(days=1)).date()),
                              help="Notebook: hôm qua. Daily lấy ngày làm việc gần nhất tính đến ngày này.")

with st.expander(":material/tune: Tham số báo cáo", expanded=False):
    p1, p2, p3 = st.columns(3)
    kpi_phong = p1.number_input("KPI phòng (tháng)", step=100_000, key=init("p_kpi_phong", K.DEFAULT_KPI_PHONG))
    kpi_tt1 = p1.number_input("KPI thử thách 1", step=100_000, key=init("p_kpi_tt1", K.DEFAULT_KPI_THUTHACH_1))
    excl_nego = p2.text_area("Loại negotiator", key=init("p_kpi_excl_nego", "\n".join(K.DEFAULT_EXCLUDED_NEGOTIATORS)))
    excl_status = p2.text_area("Loại agent có Status", key=init("p_kpi_excl_status", "\n".join(K.DEFAULT_EXCLUDED_AGENT_STATUS)))
    excl_daily = p2.text_area("Bỏ khỏi bảng Daily", key=init("p_kpi_excl_daily", "\n".join(K.DEFAULT_EXCLUDED_DAILY_AGENTS)),
                              help="Notebook: bỏ SON NGO khỏi bảng Daily performance")
    tier2 = p1.number_input("Mốc TIER 2 (OB)", step=10_000, key=init("p_kpi_tier2", K.DEFAULT_TIER2))
    tier3 = p1.number_input("Mốc TIER 3 (OB)", step=10_000, key=init("p_kpi_tier3", K.DEFAULT_TIER3))
    holidays = p3.text_area("Ngày nghỉ lễ US (YYYY-MM-DD)", height=200,
                            key=init("p_kpi_holidays", "\n".join(K.DEFAULT_HOLIDAYS)))

missing = [k for k, v in {"Export account": f_data, "NEGO AGENT.xlsx": f_agent}.items() if v is None]
if missing:
    need_files(missing)

with st.spinner("Đang xử lý..."):
    try:
        res = K.run(load_slot(f_data), load_slot(f_agent), today=today, holidays=lines(holidays),
                    excluded_negotiators=lines(excl_nego), excluded_agent_status=lines(excl_status),
                    kpi_phong=kpi_phong, kpi_thuthach_1=kpi_tt1, excluded_daily_agents=lines(excl_daily),
                    tier2=tier2, tier3=tier3)
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "kpi")
    st.stop()

b = res["kpi_box"]
dtot = res["daily"][res["daily"]["AGENT"] == "Grand Total"]
block_title(f"2 · Tổng quan đến {res['today'].strftime('%d/%m/%Y')}")
m = st.columns(5)
m[0].metric(":material/payments: Total OB (tính KPI)", f"{b['grand_total_OB']:,.0f}", border=True)
m[1].metric(":material/percent: % đạt KPI phòng", f"{b['tile_dat_KPI']:.2f}%", border=True, help=f"KPI phòng: {b['KPI_phong']:,.0f}")
m[2].metric(":material/hourglass_top: KPI pending", f"{b['KPI_pending']:,.0f}", border=True)
m[3].metric(f":material/today: Daily OB ({res['report_date'].strftime('%d/%m')})",
            f"{dtot['TOTAL_OB'].iloc[0]:,.0f}" if len(dtot) else "—", border=True)
m[4].metric(":material/event_available: Ngày LV còn lại", f"{res['remain_bus_day']}", border=True,
            help=f"MIN OB/ngày chia cho {res['bus_date_to_count']} ngày")

warnings_banner(res["warnings"])
remember("KPI Negotiator", {"Tính đến": res["today"].strftime("%d/%m/%Y"), "Total OB": f"{b['grand_total_OB']:,.0f}",
                            "% KPI phòng": f"{b['tile_dat_KPI']:.1f}%"})

styled = K.styled_tables(res)
tabs = st.tabs([":material/target: KPI tháng", ":material/today: Daily", ":material/trending_down: Theo KPI MIN", ":material/grid_on: Daily OB matrix",
                ":material/military_tech: Hit Tiers", ":material/block: Không tính KPI",
                warn_tab_label(res["warnings"]), ":material/download: Xuất file"])
with tabs[0]:
    show_html(styled["monthly"].to_html()
              + "<div style='font:700 13px Segoe UI,Arial;color:#0C4A6E;margin:16px 0 6px'>% KPI tháng — đạt &amp; pending</div>"
              + K.kpi_box_html(res), name=f"Update thuc dat KPI {res['today']:%m-%d-%Y}")
    with st.expander(":material/insights: Biểu đồ Total OB theo negotiator", expanded=False):
        mon = res["monthly"][res["monthly"]["AGENT"] != "Grand Total"].sort_values("TOTAL_OB")
        fig = px.bar(mon, x="TOTAL_OB", y=mon["AGENT"].replace("", "(không có trong NEGO AGENT)"), orientation="h",
                     color_discrete_sequence=["#0EA5E9"], title="Total OB theo negotiator",
                     text=mon["TOTAL_OB"].map(lambda v: f"{v:,.0f}"))
        fig.update_layout(xaxis_title="", yaxis_title="")
        show_chart(chart_layout(fig, 80 + 30 * len(mon)))
with tabs[1]:
    show_html(styled["daily"].to_html())
with tabs[2]:
    show_html(styled["minkpi"].to_html())
with tabs[3]:
    show_html(styled["matrix"].to_html())
with tabs[4]:
    t2, t3 = res["tier_levels"]
    tiers = res["tiers"]
    hit = {lab: int((tiers[(grp, "Status")] != "").sum())
           for lab, grp in zip(["TIER 1", "TIER 2", "TIER 3"], K.tier_labels(t2, t3))}
    st.caption(" · ".join(f"**{k}**: {v}/{len(tiers)} negotiator" for k, v in hit.items()))
    show_html(styled["tiers"].to_html(), name=f"Hit tiers {res['today']:%m-%d-%Y}")
with tabs[5]:
    st.markdown("**ACCOUNT CANCEL/PAUSED/DRAFTRECOVERY KHÔNG TÍNH VÀO KPI**")
    show_html(styled["notcount"].to_html(), name="Account khong tinh KPI")
with tabs[6]:
    warnings_panel(res["warnings"], "kpi")
with tabs[7]:
    e1, e2 = st.columns(2)
    with e1:
        download("KPI report (có màu)", to_excel_bytes({
            "KPI thang": [styled["monthly"], K.kpi_box_styler(res)], "Daily": styled["daily"], "KPI MIN": styled["minkpi"],
            "Daily OB matrix": styled["matrix"], "Hit tiers": styled["tiers"], "Khong tinh KPI": styled["notcount"]}),
            f"KPI report {res['today'].strftime('%m-%d-%Y')}.xlsx", key="kpi_xlsx", primary=True,
            drive="KPI Negotiator", period=res["today"])
    with e2:
        download("Dữ liệu tính KPI", to_excel_bytes({"Data KPI": res["data_kpi"]}), "data_kpi.xlsx", key="kpi_data")
