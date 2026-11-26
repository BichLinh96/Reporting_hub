"""TEMPLATE — chuyển 1 notebook thành 1 trang.

1. reports/<ten_bao_cao>.py: dán code xử lý vào hàm run(df1, df2, ...) -> dict.
   - Bỏ display()/print(); bỏ pd.read_excel("đường dẫn") (dữ liệu truyền vào qua tham số).
   - Chỗ nào notebook print/display cảnh báo -> warn.add("tiêu đề", data=df_canh_bao)  (xem reports/warnings.py)
   - Trả về dict các bảng kết quả + 'warnings': warn.
2. Copy file này -> views/<ten_bao_cao>.py, sửa các chỗ TODO.
3. app.py: thêm st.Page("views/<ten_bao_cao>.py", title="...", icon="...") vào nhóm menu phù hợp
   (hoặc tạo nhóm mới -> thành dropdown mới trên thanh menu).
4. views/home.py: thêm 1 dòng vào SECTIONS để hiện thẻ trên trang Tổng quan.
   Icon: tên trong bộ Material Symbols Rounded (https://fonts.google.com/icons), vd "analytics";
   trong menu/tab/metric dùng dạng ":material/analytics:".

Đổi tương đương:
  display(df)               ->  st.dataframe(df, hide_index=True)
  display(df.style...)      ->  show_html(styler.to_html())
  display(HTML(html))       ->  show_html(html)
  df.to_excel("out.xlsx")   ->  download("⬇️ out.xlsx", to_excel_bytes({"Sheet1": df}), "out.xlsx")
  biến cấu hình đầu notebook ->  st.text_area / st.date_input với key=init("p_...", mặc_định)
"""
import streamlit as st

from core.data_loader import file_slot, load_slot
from core.export import to_excel_bytes
from core.ui import (block_title, download, need_files, page_header, show_html, warn_tab_label,
                     warnings_banner, warnings_panel)

# from reports import ten_bao_cao as R   # TODO

page_header("TODO Tên báo cáo", "TODO mô tả ngắn", eyebrow="TODO Nhóm", icon="analytics")  # icon: tên Material Symbols

with st.container(border=True):
    block_title("1 · Dữ liệu đầu vào")
    c1, c2 = st.columns(2)
    with c1:
        f_main = file_slot("todo_main", "TODO File chính")          # slot key phải duy nhất
    with c2:
        f_ref = file_slot("todo_ref", "TODO File phụ", required=False)

missing = [k for k, v in {"TODO File chính": f_main}.items() if v is None]
if missing:
    need_files(missing)

res = {"table": load_slot(f_main), "warnings": None}  # TODO: res = R.run(load_slot(f_main), load_slot(f_ref))

if res["warnings"] is not None:
    warnings_banner(res["warnings"])
    tab_rpt, tab_warn, tab_exp = st.tabs([":material/bar_chart: Báo cáo", warn_tab_label(res["warnings"]), ":material/download: Xuất file"])
    with tab_warn:
        warnings_panel(res["warnings"], "todo")
else:
    tab_rpt, tab_exp = st.tabs([":material/bar_chart: Báo cáo", ":material/download: Xuất file"])

with tab_rpt:
    st.dataframe(res["table"], hide_index=True, width="stretch")
with tab_exp:
    download("Tải Excel", to_excel_bytes({"Report": res["table"]}), "TODO.xlsx", primary=True)
