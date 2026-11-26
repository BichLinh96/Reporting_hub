import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (init, block_title, download, lines, need_files, page_header, remember, warn_tab_label,
                     warnings_banner, warnings_panel)
from reports import check_sif as C

DEFAULT_REQUEST_FREESIF = [
    "9538101b-02a4-47c4-b012-20be12ba1bce", "6d1e8e7c-a1a1-4090-9a06-91b57b02b2e4",
    "df07ed69-f0d9-43d8-8685-46deaa3f8501", "499c3ee5-eb5a-427b-a486-8217623d257b",
    "51f11b47-0d8a-4d85-8125-d5c7a464169f", "91f0ad50-5e67-469d-8a92-f81b8ec3d20e",
    "dd157323-30cb-4364-b6a0-69a92351bfa8", "81e8ca49-71e0-4fd6-b083-b956b0b022ef",
    "43541928-b75d-465f-8cfc-a8aebfad3179",
]

page_header(title="Check upload SIF", icon="cloud_done", subtitle="Tìm account chưa upload SIF, SIF cũ (≥ 2 tháng) và account free-SIF",
            eyebrow="Check data")

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2 = st.columns(2)
    with c1:
        f_1 = file_slot("sif_settlement", "SettlementAccountList", help="vd: SettlementAccountList (10).xlsx")
    with c2:
        f_2 = file_slot("sif_export", "Export danh sách account", help="vd: export (69).csv")

with st.expander(":material/tune: Danh sách Liability Id đặc biệt", expanded=False):
    p1, p2 = st.columns(2)
    request_freesif = p1.text_area("Request free-SIF (mỗi dòng 1 Liability Id)", height=220,
                                   key=init("p_sif_request", "\n".join(DEFAULT_REQUEST_FREESIF)))
    not_sif = p2.text_area("Not SIF (mỗi dòng 1 Liability Id)", height=220, key=init("p_sif_not", ""))
    st.caption("Free-SIF = Y khi creditor chứa: " + ", ".join(C.FREE_SIF_KEYWORDS)
               + "; hoặc Synchrony có > 3 payments; hoặc Chase có > 4 payments.")

missing = [k for k, v in {"SettlementAccountList": f_1, "Export": f_2}.items() if v is None]
if missing:
    need_files(missing)

with st.spinner("Đang kiểm tra..."):
    try:
        res = C.run(load_slot(f_1), load_slot(f_2), lines(request_freesif), lines(not_sif))
    except Exception as e:  # noqa: BLE001
        st.error(f"Lỗi khi xử lý: {e}")
        st.exception(e)
        st.stop()

if not res["ok"]:
    warnings_panel(res["warnings"], "sif")
    st.stop()

mt = res["metrics"]
block_title("2 · Kết quả")
m = st.columns(5)
m[0].metric(":material/folder_open: Tổng account", f"{mt['total']:,}", border=True)
m[1].metric(":material/cloud_off: Chưa upload SIF", f"{mt['missing_sif']:,}", border=True)
m[2].metric(":material/history: Old SIF", f"{mt['old_sif']:,}", border=True)
m[3].metric(":material/redeem: Free-SIF = Y", f"{mt['free_sif']:,}", border=True)
m[4].metric(":material/flag: Cần xử lý (xuất file)", f"{mt['exported']:,}", border=True)

warnings_banner(res["warnings"])
remember("Check upload SIF", {"Tổng account": f"{mt['total']:,}", "Cần xử lý": f"{mt['exported']:,}"})

tab_exp, tab_all, tab_warn, tab_dl = st.tabs([":material/flag: Cần xử lý", ":material/table_view: Toàn bộ", warn_tab_label(res["warnings"]),
                                             ":material/download: Xuất file"])
with tab_warn:
    warnings_panel(res["warnings"], "sif")
col_cfg = {"Link": st.column_config.LinkColumn("Link", display_text="Mở CRM")}


def filtered(df, key):
    c1, c2 = st.columns([2, 3])
    negos = sorted(df["Negotiator"].dropna().astype(str).unique())
    sel = c1.multiselect("Negotiator", negos, key=f"{key}_nego", placeholder="Tất cả")
    q = c2.text_input("Tìm (Liability Id, Account, Client, Creditor)", key=f"{key}_q")
    out = df
    if sel:
        out = out[out["Negotiator"].astype(str).isin(sel)]
    if q:
        cols = [c for c in ["Liability Id", "Account Number", "Client Name", "Current Creditor Name"] if c in out]
        mask = out[cols].astype(str).apply(lambda s: s.str.contains(q, case=False, na=False)).any(axis=1)
        out = out[mask]
    st.caption(f"{len(out):,} dòng")
    st.dataframe(out, hide_index=True, width="stretch", height=480, column_config=col_cfg)


with tab_exp:
    filtered(res["df_exp"], "exp")
with tab_all:
    filtered(res["df_final"], "all")
with tab_dl:
    e1, e2 = st.columns(2)
    with e1:
        download("final_df.xlsx (cần xử lý)", to_excel_bytes({"Sheet1": res["df_exp"]}), "final_df.xlsx",
                 key="sif_exp", primary=True)
    with e2:
        download("Toàn bộ kết quả kiểm tra", to_excel_bytes({"Sheet1": res["df_final"]}),
                 "check_sif_all.xlsx", key="sif_all")
