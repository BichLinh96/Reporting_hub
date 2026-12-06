# Reporting Hub

Gộp các notebook báo cáo vào một web app Streamlit (theme xanh da trời, có nút **🌙 Dark** ở góc phải thanh menu để chuyển Light/Dark). Menu ngang phía trên, mỗi nhóm là một dropdown:

| Menu | Trang | Notebook gốc |
|---|---|---|
| Dashboard | Tổng quan | — (thẻ báo cáo, kết quả trong phiên, file đang dùng) |
| Sales | Daily Sales Report | `Daily_Sales_report_formatted.ipynb` |
| Sales | Monthly Sales Report | `Monthly_Sales_report_formatted.ipynb` |
| Nego | KPI Negotiator | `KPI_report_new.ipynb` |
| Nego | Chia Profile | `ChiaProfile_new.ipynb` |
| Audit SIF | Audit SIF Report | `Audit_SIF_report.ipynb` |
| Check data | Check upload SIF | `Check_upload_SIF.ipynb` |
| Check data | Check dup task | `Check_dup_task.ipynb` |
| Check data | Map scrub account | `Map_scrub_account.ipynb` (map_accounts.py) |

## Chạy trên máy

```bash
cd reporting_app
python -m venv .venv
# Windows: .venv\Scripts\activate    |   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Mở `http://localhost:8501`.

App chạy được trên **pandas 2.x và 3.x** (đã test 2.3.3 và 3.1.1, kết quả giống hệt nhau).
Nếu gặp lỗi `Pandas requires version '3.1.6' or newer of 'jinja2'`, chạy: `pip install -U jinja2`
(hoặc `pip install -r requirements.txt` lại).
App **không cần matplotlib** (màu gradient cột RANKING được tính sẵn trong `reports/colormap.py`, giống hệt màu RdYlGn_r của notebook). Sửa code rồi lưu là app tự tải lại (bấm **Rerun** nếu được hỏi).

## Cách dùng

1. Chọn báo cáo trên menu → upload file vào từng ô (ô có nhãn *tuỳ chọn* có thể bỏ trống).
2. Báo cáo tự chạy khi đủ file bắt buộc. Tham số (ngày chạy, ngày lễ, danh sách loại trừ, Liability Id
   request free-SIF…) nằm trong mục **⚙️ Tham số** — trước đây phải sửa tay trong notebook.
3. Cảnh báo: dòng tóm tắt hiện ngay trên báo cáo; chi tiết từng cảnh báo + bảng dữ liệu + nút tải nằm ở tab **⚠️ Cảnh báo**.
4. Tab **⬇️ Xuất file**: các file Excel giống notebook (`Sales report MM.YYYY.xlsx`, `combined_dataframes.xlsx`,
   `need_fix_status.xlsx`, `Data_fault.xlsx`, `final_df.xlsx`).

File đã upload được giữ trong phiên làm việc khi chuyển trang (Ref.xlsx upload một lần, dùng cho cả Daily và Monthly).
Tải lại trang (F5) hoặc đóng tab là mất — file không được lưu xuống ổ đĩa.

## Cảnh báo được giữ từ notebook

| Báo cáo | Cảnh báo |
|---|---|
| Daily / Monthly | File chưa upload (dùng bảng rỗng như notebook) · Trùng ProfileID · New vendor · Vendor unknown line |
| Monthly | 🚨 Số dòng cần đổi status về trước cuối tháng (kèm bảng + tải `need_fix_status.xlsx`) |
| Daily | Không có Billable ngày trước → dùng Enroll ngày trước (giống notebook) |
| Audit SIF | Thiếu cột · Mã lỗi trong task list không có trong Fault code |
| Check SIF | Thiếu cột · Trùng Account Number · Liability Id trong danh sách request/not sif không có trong file |
| Chia Profile | 🚨 Profile vi phạm (nhiều Negotiator / ngoài danh sách Agent / rỗng) · ProfileId trùng trong file enrolled date · Profile không có EnrolledDate · Level không có trong thứ tự sắp xếp (được xếp ngay trước Grand Total) |
| KPI Negotiator | Negotiator không có trong NEGO AGENT (dòng AGENT trống trong bảng) |
| Check dup task | Dòng không đọc được Status Date |
| Map scrub | Nhiều dòng map vào cùng một account export · Profile ID không có trong sheet export |

## Cấu trúc

```
reporting_app/
├── app.py                    # menu (st.navigation, position="top")
├── assets/                   # logo
├── views/                    # giao diện từng trang
├── reports/                  # LOGIC — chép từ notebook, chỉ pandas, không streamlit
│   ├── sales_common.py       # hàm dùng chung Daily & Monthly (merge_ref, pivot...)
│   ├── sales_daily.py / daily_render.py       # logic / HTML giống notebook
│   ├── sales_monthly.py / monthly_render.py   # logic / HTML + Excel giống notebook
│   ├── audit_sif.py
│   ├── check_sif.py
│   ├── nego_kpi.py / nego_chia_profile.py
│   ├── check_dup_task.py / map_scrub.py
│   └── warnings.py           # cấu trúc cảnh báo
├── core/                     # upload, giao diện, xuất Excel dùng chung
├── templates/page_template.py
└── .streamlit/config.toml
```

Logic trong `reports/` không phụ thuộc giao diện, có thể import trong notebook để kiểm tra:

```python
from reports import sales_monthly as M
res = M.run({"enroll": df_enroll, "billable": df_billable, "1stDraft": None, "cancel": None},
            ref_line, ref_agent, M.default_month_end())
res["report_sections"]["PERFORMANCE"][0][1]   # bảng Performance theo Agent
```

Sau này muốn chạy tự động theo lịch: viết script gọi các hàm `run(...)` này, không cần sửa giao diện.

## Theme Light / Dark

Nút **Dark** ở góc phải thanh menu — **riêng cho từng người dùng**: mỗi trình duyệt tự nhớ lựa chọn,
không ảnh hưởng người khác, đổi theme không chạy lại trang và không mất file đã tải lên.
Màu nền Streamlit khai báo trong `.streamlit/config.toml` (`[theme.light]`, `[theme.dark]`); màu riêng của app ở
`core/ui.py` (`THEME_VARS`, `SECTION_COLORS`, `METRIC_ACCENTS`). Bảng báo cáo luôn nằm trên nền sáng.

## Check unmapped account (Google Sheet)

Việc check chạy trên Google Sheet (Apps Script trong bộ *unmapped_checker*). Trang **Check data → Check unmapped account**
chỉ có: nút mở Sheet + tải file dữ liệu mới lên Sheet. Cấu hình trong Secrets:

```toml
[unmapped]
sheet_url  = "https://docs.google.com/spreadsheets/d/..../edit"
webapp_url = "https://script.google.com/macros/s/..../exec"
token      = "giống WEBAPP_TOKEN trong Code.gs"
```

## Lưu báo cáo lên Google Drive

Tab **Xuất file** của các báo cáo có nút **Lưu lên Google Drive** (lưu vào thư mục Drive của công ty, chuyển thành
Google Sheets). Cài đặt 1 lần theo `google_drive/HUONG_DAN.md`. Chưa cài thì nút không hiện.

## Icon

Dùng bộ **Material Symbols Rounded** có sẵn trong Streamlit (không cần mạng), kiểu icon đặc trên ô gradient màu.
Tra tên icon tại https://fonts.google.com/icons. Trong menu/tab/thẻ số liệu: `":material/ten_icon: Nhãn"`;
trong HTML tự viết: `icon_badge("ten_icon", màu)` hoặc `ms("ten_icon")` (`core/icons.py`).

## Chụp ảnh biểu đồ & bảng

- Biểu đồ: nút **máy ảnh** ở góc phải biểu đồ (Plotly) → PNG nền trắng, nét gấp đôi.
- Bảng báo cáo: nút **Chụp ảnh bảng** phía trên mỗi bảng (dùng `static/html2canvas.min.js`, MIT, đi kèm app — không cần internet).
  Nút **Sao chép** (copy thẳng vào clipboard) chỉ hiện khi mở app bằng `https://` hoặc `localhost`.
- Cần `enableStaticServing = true` trong `.streamlit/config.toml` (đã bật).

## Thêm báo cáo mới

Xem hướng dẫn ở đầu `templates/page_template.py`. Màu theme: `.streamlit/config.toml` và CSS trong `core/ui.py` (biến `--sky-*`).

## Deploy miễn phí qua GitHub (Streamlit Community Cloud)

1. Đưa thư mục lên một repo GitHub **Private**. `.gitignore` đã chặn mọi file `.csv/.xlsx`.
2. share.streamlit.io → đăng nhập GitHub → **Create app** → chọn repo, file chính **`app.py`**.
3. Trong cài đặt chia sẻ của app, chỉ cho phép những email được mời xem.

Khi deploy, file upload được xử lý trên server của dịch vụ host. Dữ liệu khách hàng thì nên hỏi chính sách công ty
trước; chưa chắc thì cứ chạy localhost.
