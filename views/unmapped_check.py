import pandas as pd
import streamlit as st

from core import sheet_bridge as SB
from core.data_loader import file_slot, read_table_text, sheet_names
from core.ui import block_title, page_header

page_header(title="Check unmapped account", icon="manage_search", eyebrow="Check data",
            subtitle="Tải dữ liệu mới lên Google Sheet và chạy check (label, lý do không map được, note) ngay trên Sheet")

cfg = SB.config()
TEXT_COLS = ("Profile ID", "Account #", "Link", "Client", "Creditor", "Original Creditor")

# ------------------------------------------------------------------ 1. Tải dữ liệu mới lên Sheet
with st.container(border=True):
    block_title("1 · Cập nhật dữ liệu mới vào Google Sheet")
    if not SB.can_upload(cfg):
        st.info("Chưa kết nối web app của Google Sheet nên chưa tải dữ liệu lên được. Cài đặt theo mục **9** trong "
                "`HUONG_DAN_APPS_SCRIPT.md`, rồi khai báo `[unmapped] webapp_url` và `token` trong Secrets của app.",
                icon=":material/link_off:")
    else:
        f = file_slot("unmapped_upload", "File dữ liệu unmapped mới", types=("xlsx", "xls", "csv"),
                      help="Tên cột giống tiêu đề trên Sheet (Client, Profile ID, Link, Account #, Creditor, "
                           "Original Creditor, Balance, Offer 1-4, Date, Audit...). Thứ tự cột tuỳ ý.")
        if f is not None:
            name, data = f
            sheet = 0
            if not name.lower().endswith(".csv"):
                names = sheet_names(data)
                if len(names) > 1:
                    sheet = st.selectbox("Sheet trong file", names, key="unmapped_upload_sheet")
            try:
                df = read_table_text(name, data, sheet, TEXT_COLS)
            except Exception as e:  # noqa: BLE001
                st.error(f"Không đọc được file **{name}**: {e}")
                st.stop()
            df = df.dropna(how="all")
            if st.session_state.get("_unmapped_upload_file") != (name, len(data)):   # file mới -> xoá kết quả cũ
                st.session_state["_unmapped_upload_file"] = (name, len(data))
                st.session_state.pop("_unmapped_upload_result", None)
            df.columns = [" ".join(str(c).split()) for c in df.columns]

            info = st.session_state.get("_unmapped_sheet_info")
            if info is None or not info.get("ok"):
                with st.spinner("Đang đọc tiêu đề Google Sheet..."):
                    info = SB.sheet_info(cfg)
                st.session_state["_unmapped_sheet_info"] = info
            if not info.get("ok"):
                st.error(f"Không đọc được Google Sheet: {info.get('error')}", icon=":material/error:")
                st.session_state.pop("_unmapped_sheet_info", None)
                st.stop()

            header = [h for h in info.get("header", []) if h]
            low = {h.lower(): h for h in header}
            OUT = {"label", "check date", "reason can't map", "note", "check dup", "match type", "crm account"}
            has_out = [c for c in df.columns if c.lower() in OUT]
            keep_out = False
            if has_out:
                keep_out = st.checkbox("Ghi cả các cột kết quả có sẵn trong file (" + ", ".join(has_out) + ")",
                                       value=False, key="unmapped_keep_out",
                                       help="Mặc định bỏ qua để các dòng mới được check từ đầu "
                                            "(dòng đã có label sẽ không được check).")
                if not keep_out:
                    df = df.drop(columns=has_out)
            matched = [c for c in df.columns if c.lower() in low]
            ignored = [c for c in df.columns if c.lower() not in low]
            need = [c for c in ("Profile ID", "Account #") if c.lower() not in {m.lower() for m in matched}]

            m1, m2, m3 = st.columns(3)
            m1.metric(":material/table_rows: Dòng trong file", f"{len(df):,}", border=True)
            m2.metric(":material/view_column: Cột khớp với Sheet", f"{len(matched)}/{len(df.columns)}", border=True)
            m3.metric(":material/description: Sheet hiện có", f"{info.get('rows', 0):,} dòng", border=True,
                      help=f"Sheet: {info.get('sheet')}")
            if ignored:
                st.warning("Các cột không có trên Sheet sẽ **bỏ qua**: " + ", ".join(f"`{c}`" for c in ignored),
                           icon=":material/warning:")
            if need:
                st.error("File thiếu cột bắt buộc: " + ", ".join(f"`{c}`" for c in need), icon=":material/error:")
                st.stop()
            with st.expander(f"Xem trước dữ liệu ({min(len(df), 200):,} dòng đầu)", icon=":material/visibility:"):
                st.dataframe(df[matched].head(200), hide_index=True, width="stretch")

            st.caption("Dòng **trùng y hệt** (cùng Profile ID + Account # + Date) với dòng đã có trên Sheet hoặc trong "
                       "file sẽ được bỏ qua. Cùng account nhưng **Date mới hơn** vẫn được thêm — khi check, chương trình "
                       "chỉ lấy dòng Date mới nhất.")
            if st.button(f"Thêm {len(df):,} dòng vào Google Sheet", type="primary", icon=":material/upload:",
                         key="unmapped_do_upload"):
                with st.spinner("Đang ghi vào Google Sheet..."):
                    res = SB.append_rows(cfg, df[matched])
                st.session_state["_unmapped_upload_result"] = res
                st.session_state.pop("_unmapped_sheet_info", None)      # số dòng trên Sheet đã đổi
            res = st.session_state.get("_unmapped_upload_result")
            if res:
                if res.get("ok"):
                    st.success(f"Đã thêm **{res.get('added', 0):,}** dòng vào sheet *{res.get('sheet')}*"
                               + (f", bỏ qua **{res.get('skipped', 0):,}** dòng trùng" if res.get("skipped") else "")
                               + ". Mở Sheet và chạy **Check unmapped → ▶ Check các dòng chưa có label**.",
                               icon=":material/cloud_done:")
                else:
                    st.error(f"Ghi vào Google Sheet thất bại: {res.get('error')}", icon=":material/cloud_off:")

# ------------------------------------------------------------------ 2. Mở Sheet và chạy check
with st.container(border=True):
    block_title("2 · Chạy check trên Google Sheet")
    url = cfg.get("sheet_url")
    if url:
        st.link_button("Mở Google Sheet Check unmapped", url, type="primary", icon=":material/open_in_new:")
    else:
        st.info("Chưa khai báo link Sheet: thêm `[unmapped] sheet_url = \"https://docs.google.com/...\"` vào Secrets.",
                icon=":material/link_off:")
    st.markdown(
        "1. Trên Sheet, mở menu **Check unmapped → ▶ Check các dòng chưa có label**.\n"
        "2. Dán **token CRM** (F12 → Network → request tới `vn.ssiapi.com` → Headers → phần sau `Bearer `) → **Chạy**.\n"
        "3. Kết quả ghi vào các cột **label · Check date · Reason can't map · Note · Check dup**. "
        "Lọc `label = Unknown` để xem các dòng cần kiểm tra tay.")
    with st.expander("Gặp lỗi 403 / CRM chặn máy chủ Google?", icon=":material/help:"):
        st.markdown(
            "Dùng **chương trình Python** chạy trên máy công ty (thư mục `python/` trong bộ *unmapped_checker*): "
            "tải Sheet về dạng .xlsx → `bash run_linux_mac.sh` (hoặc `run_windows.bat`) → dán token → "
            "dán các cột kết quả lại vào Sheet. Hướng dẫn: `HUONG_DAN_PYTHON.md`.\n\n"
            "Quy tắc dò khớp (giống nhau ở cả 2 cách): `LOGIC_DO_KHOP.md`.")
