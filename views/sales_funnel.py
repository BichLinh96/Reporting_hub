import pandas as pd
import streamlit as st

from core.data_loader import file_slot, load_slot, sheet_names
from core.export import to_excel_bytes
from core.ui import (show_chart, block_title, download, init, need_files, page_header, remember, show_html, warn_tab_label,
                     warnings_banner, warnings_panel)
from reports import sales_funnel as SF

page_header(title="Sales Funnel Dashboard", icon="filter_alt", eyebrow="Dashboard",
            subtitle="Phần 1 – Hiệu quả chung (Total lead → Has report → Enrolled → WC) · "
                     "Phần 2 – Hiệu quả Billable")

# Chữ của dashboard đổi màu theo theme (notebook mặc định chữ tối trên nền trắng)
st.html("""<style>
.dash-wrap, .dash-head h2, .part h3 { color: var(--ink) !important; }
.dash-head .meta, .part .q, .sec { color: var(--muted) !important; }
.part { border-bottom-color: var(--line) !important; }
.part .no { background: var(--sky-600) !important; }
</style>""")

# ---------------- Dữ liệu ----------------
with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2 = st.columns([3, 2])
    with c1:
        f_x = file_slot("funnel_file", "Marketing report (Excel)", types=("xlsx", "xls"),
                        help="vd: Marketing report Nov 2025.xlsx — cần các cột: " + ", ".join(SF.REQUIRED_COLS))
    with c2:
        sheet = None
        if f_x is not None:
            sheets = sheet_names(f_x[1])
            sheet = st.selectbox("Sheet", sheets,
                                 index=sheets.index("BillingDate") if "BillingDate" in sheets else 0, key="funnel_sheet")

if f_x is None:
    need_files(["Marketing report"])


@st.cache_data(show_spinner=False)
def _prepare(name, data, sheet_name):
    from core.data_loader import read_table
    return SF.prepare_data(read_table(name, data, sheet_name))


try:
    df_report = _prepare(f_x[0], f_x[1], sheet)
except ValueError as e:
    st.error(f"**{e}**  \nKiểm tra lại sheet đã chọn (notebook dùng sheet `BillingDate`).", icon=":material/error:")
    st.stop()

if df_report.empty:
    st.warning("Sheet không có dòng nào có Created Date hợp lệ.", icon=":material/warning:")
    st.stop()

# ---------------- Bộ lọc ----------------
DEFAULT_MIN_LEAD = 10
months_options = sorted(df_report["Created_Month"].unique())
opt = {c: sorted(df_report[c].unique().tolist()) for c in ["Frontend Company", "Vendor", "Assignee"]}
KEYS = {"Frontend Company": "p_funnel_frontend", "Vendor": "p_funnel_vendor", "Assignee": "p_funnel_assignee"}

# Giữ lại lựa chọn hợp lệ khi đổi file (bỏ giá trị không còn trong dữ liệu mới)
if "p_funnel_months" in st.session_state:
    prev = st.session_state["p_funnel_months"]
    kept = [m for m in prev if m in months_options]
    # đổi sang file khác mà không còn tháng nào khớp -> chọn lại tất cả; còn nếu người dùng tự bỏ hết thì giữ nguyên
    st.session_state["p_funnel_months"] = kept if (kept or not prev) else months_options
for col, k in KEYS.items():
    if k in st.session_state:
        st.session_state[k] = [v for v in st.session_state[k] if v in opt[col]]


def _reset():
    st.session_state["p_funnel_months"] = months_options
    for k in KEYS.values():
        st.session_state[k] = []
    st.session_state["p_funnel_min_lead"] = DEFAULT_MIN_LEAD


with st.container(border=True):
    block_title("2 · Bộ lọc")
    g = st.columns(4)
    months = g[0].multiselect("Tháng (Created Date)", months_options, key=init("p_funnel_months", months_options))
    sel = {}
    for gc, (col, k) in zip(g[1:], KEYS.items()):
        sel[col] = gc.multiselect(col, opt[col], key=init(k, []), placeholder="Tất cả")
    b1, b2, _ = st.columns([2, 1, 3], vertical_alignment="bottom")
    min_lead = b1.slider("Lead tối thiểu/tháng", 1, 50, key=init("p_funnel_min_lead", DEFAULT_MIN_LEAD),
                         help="Ẩn các tháng có quá ít lead. Kéo về 1 để hiện tất cả.")
    b2.button("Đặt lại bộ lọc", icon=":material/refresh:", on_click=_reset, width="stretch")
    st.caption("Để trống Frontend Company / Vendor / Assignee = không lọc.")

if not months:
    st.warning("Vui lòng chọn ít nhất một tháng.", icon=":material/warning:")
    st.stop()

f = df_report[df_report["Created_Month"].isin(months)]
desc = []
for col, name in [("Frontend Company", "Frontend"), ("Vendor", "Vendor"), ("Assignee", "Assignee")]:
    if sel[col]:
        f = f[f[col].isin(sel[col])]
        desc.append(f"{name}: {sel[col][0]}" if len(sel[col]) == 1 else f"{name}: {len(sel[col])} đã chọn")
filters_txt = " · ".join(desc) if desc else "Tất cả frontend, vendor, assignee"

# ---------------- Tính toán ----------------
with st.spinner("Đang dựng dashboard..."):
    parts = SF.dashboard_parts(f, min_lead, filters_txt)

    # Dữ liệu cho tab Cảnh báo / Xuất file (cùng cách lọc tháng ít lead như dashboard)
    f_all = SF.add_flags(f)
    tables = {}
    f_used = f_all
    if not f_all.empty:
        size = f_all.groupby("Month").size()
        f_used = f_all[~f_all["Month"].isin(size[size < min_lead].index)]
    if not f_used.empty:
        p1 = SF.funnel_counts(f_used, "Month")
        p1.index.name = "Created Month"
        p1t = SF.with_total(p1)
        p2t = pd.concat([SF.rates(p1), SF.rates(p1t.tail(1))])
        tables = {"So luong theo thang": SF.style_pivot1(p1t), "Ty le": SF.style_pivot2(p2t),
                  "Billable theo thang": SF.style_billable_month(SF.billable_month_table(f_used)),
                  "Theo Vendor": SF.style_vendor(SF.vendor_table(f_used))}
    warn = SF.funnel_warnings(f_used) if not f_used.empty else SF.funnel_warnings(f_all)

if not f_used.empty:
    t = f_used[SF.STAGES].sum()
    remember("Sales Funnel", {"Lead": f"{int(t['Total_lead']):,}", "Enrolled": f"{int(t['Enrolled']):,}",
                              "WC": f"{int(t['WC']):,}"})

warnings_banner(warn)

tab_dash, tab_warn, tab_data, tab_exp = st.tabs([":material/filter_alt: Dashboard", warn_tab_label(warn),
                                                 ":material/table_view: Dữ liệu", ":material/download: Xuất file"])
with tab_dash:
    i = 0
    while i < len(parts):
        kind, obj = parts[i]
        if kind == "fig":
            # 2 biểu đồ liền nhau -> xếp cạnh nhau
            if i + 1 < len(parts) and parts[i + 1][0] == "fig":
                c1, c2 = st.columns(2)
                show_chart(obj, c1)
                show_chart(parts[i + 1][1], c2)
                i += 2
                continue
            show_chart(obj)
        elif "<table" in obj:  # bảng định dạng (Styler) -> khung nền sáng, đọc rõ ở cả 2 theme
            show_html(obj)
        else:                  # CSS, tiêu đề, thẻ KPI
            st.html(obj)
        i += 1
with tab_warn:
    warnings_panel(warn, "funnel")
with tab_data:
    st.caption(f"{len(f):,} lead sau khi lọc (chỉ các cột dùng cho báo cáo).")
    st.dataframe(f.drop(columns=[c for c in f.columns if c.endswith("_clean")]), hide_index=True,
                 width="stretch", height=480)
with tab_exp:
    if tables:
        download("Sales funnel (các bảng, có màu)", to_excel_bytes(tables, index=True),
                 f"Sales funnel {months[0]}_{months[-1]}.xlsx", key="funnel_xlsx", primary=True)
    download("Dữ liệu đã lọc", to_excel_bytes({"Data": f}), "sales_funnel_data.xlsx", key="funnel_data")
