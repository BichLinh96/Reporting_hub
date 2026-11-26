import plotly.express as px
import streamlit as st

from core.data_loader import file_slot, load_slot, sheet_names
from core.export import to_excel_bytes
from core.ui import (block_title, chart_layout, download, init, need_files, page_header, remember, stem,
                     warn_tab_label, warnings_banner, warnings_panel)
from reports import map_scrub as MS

page_header(title="Map scrub account", icon="join_inner", subtitle="Đối soát Account # với Account Number trong cùng Profile ID: "
            "exact → chuỗi con → che số → gần giống", eyebrow="Check data")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2 = st.columns([2, 2])
    with c1:
        f_x = file_slot("scrub_file", "File Excel (2 sheet: cần map & export)", types=("xlsx", "xls"),
                        help="vd: UnmappedScrubAccounts.xlsx — tải từ Google Sheets: File > Download > .xlsx")
    with c2:
        thr = st.slider("Ngưỡng fuzzy match", 0.50, 1.00, step=0.01, key=init("p_scrub_thr", MS.DEFAULT_FUZZY_THRESHOLD),
                        help="Điểm giống nhau tối thiểu để coi là cùng account (script gốc: 0.75)")

if f_x is None:
    need_files(["File Excel"])

sheets = sheet_names(f_x[1])
s1, s2 = st.columns(2)
sh_map = s1.selectbox("Sheet cần map (Profile ID, Account #)", sheets,
                      index=sheets.index("Sheet1") if "Sheet1" in sheets else 0, key="scrub_sh1")
sh_exp = s2.selectbox("Sheet export (Profile Id, Account Number)", sheets,
                      index=sheets.index("export") if "export" in sheets else min(1, len(sheets) - 1), key="scrub_sh2")

with st.spinner("Đang đối soát..."):
    try:
        res = MS.run(load_slot(f_x, sh_map), load_slot(f_x, sh_exp), fuzzy_threshold=thr)
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "scrub")
    st.stop()

r = res["result"]
counts = r["Match_Type"].value_counts()
matched = int(counts.reindex(["EXACT_MATCH", "SUBSTRING_MATCH", "MASKED_MATCH", "FUZZY_MATCH"]).fillna(0).sum())
block_title("2 · Kết quả")
m = st.columns(5)
m[0].metric(":material/list_alt: Tổng dòng", f"{len(r):,}", border=True)
m[1].metric(":material/check_circle: Đã map", f"{matched:,}", f"{matched / len(r):.0%}" if len(r) else None, border=True)
m[2].metric(":material/done_all: Exact / Substring", f"{counts.get('EXACT_MATCH', 0) + counts.get('SUBSTRING_MATCH', 0):,}", border=True)
m[3].metric(":material/blur_on: Masked / Fuzzy", f"{counts.get('MASKED_MATCH', 0) + counts.get('FUZZY_MATCH', 0):,}", border=True)
m[4].metric(":material/link_off: Không map được", f"{counts.get('NO_CLOSE_MATCH', 0) + counts.get('PROFILE_NOT_IN_EXPORT', 0) + counts.get('NO_DATA', 0):,}",
            border=True)
warnings_banner(res["warnings"])
remember("Map scrub account", {"Tổng dòng": f"{len(r):,}", "Đã map": f"{matched:,}"})

ORDER = ["EXACT_MATCH", "SUBSTRING_MATCH", "MASKED_MATCH", "FUZZY_MATCH", "NO_CLOSE_MATCH", "PROFILE_NOT_IN_EXPORT", "NO_DATA"]
COLORS = {"EXACT_MATCH": "#0369A1", "SUBSTRING_MATCH": "#0284C7", "MASKED_MATCH": "#38BDF8", "FUZZY_MATCH": "#7DD3FC",
          "NO_CLOSE_MATCH": "#F59E0B", "PROFILE_NOT_IN_EXPORT": "#E11D48", "NO_DATA": "#94A3B8"}

tab_res, tab_warn, tab_exp = st.tabs([":material/join_inner: Kết quả map", warn_tab_label(res["warnings"]), ":material/download: Xuất file"])
with tab_res:
    c1, c2 = st.columns([1, 2])
    with c1:
        fig = px.pie(res["summary"], names="Match_Type", values="Số dòng", hole=0.5, color="Match_Type",
                     color_discrete_map=COLORS, title="Phân loại kết quả")
        fig.update_traces(textinfo="value")
        st.plotly_chart(chart_layout(fig, 360), width="stretch")
    with c2:
        types = st.multiselect("Lọc Match_Type", [t for t in ORDER if t in counts.index], placeholder="Tất cả")
        view = r[r["Match_Type"].isin(types)] if types else r
        st.caption(f"{len(view):,} dòng")
        st.dataframe(view, hide_index=True, width="stretch", height=420,
                     column_config={"Match_Score": st.column_config.ProgressColumn("Match_Score", min_value=0.0,
                                                                                   max_value=1.0, format="%.2f")})
with tab_warn:
    warnings_panel(res["warnings"], "scrub")
with tab_exp:
    out = f"{stem(f_x[0])}_Mapped.xlsx"
    download(f"{out}", to_excel_bytes({"Sheet1_Result": r, "export": res["export"]}), out, key="scrub_xlsx",
             primary=True)
