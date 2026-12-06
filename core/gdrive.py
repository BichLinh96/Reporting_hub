"""Lưu báo cáo lên Google Drive của công ty (qua Google Apps Script web app).

Cách hoạt động
--------------
App gửi file Excel (đã format) tới 1 web app Apps Script chạy bằng tài khoản Google Workspace của bạn.
Apps Script lưu file vào thư mục Drive bạn chọn: <Thư mục gốc>/<Tên báo cáo>/<yyyy-mm>/<tên file>
và (nếu bật) chuyển thành Google Sheets để xem ngay trên trình duyệt.
Ai được xem: những người bạn share thư mục gốc trên Drive — quản lý quyền như mọi thư mục Drive khác.

Cấu hình (Streamlit Cloud: App settings → Secrets; chạy local: .streamlit/secrets.toml)
    [drive]
    url = "https://script.google.com/macros/s/XXXXXXXX/exec"
    token = "chuỗi bí mật giống TOKEN trong Apps Script"

Chưa cấu hình -> nút Lưu lên Drive không hiện, app vẫn chạy bình thường.
Mã Apps Script và hướng dẫn: thư mục google_drive/ (Code.gs, HUONG_DAN.md).
"""
from __future__ import annotations

import base64
import datetime as _dt

import requests
import streamlit as st

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _config() -> dict | None:
    try:
        cfg = st.secrets.get("drive")
    except Exception:           # chưa có file secrets
        return None
    if not cfg or not cfg.get("url") or not cfg.get("token"):
        return None
    return {"url": str(cfg["url"]).strip(), "token": str(cfg["token"]).strip()}


def is_configured() -> bool:
    return _config() is not None


def save_to_drive(data: bytes, filename: str, folder: str, convert: bool = True,
                  mime: str = XLSX_MIME, timeout: int = 90) -> dict:
    """Gửi file lên Drive. Trả về dict {ok, url, name, converted, error}."""
    cfg = _config()
    if not cfg:
        return {"ok": False, "error": "Chưa cấu hình [drive] trong Secrets."}
    payload = {
        "token": cfg["token"],
        "folder": folder,
        "filename": filename,
        "mimeType": mime,
        "convert": bool(convert),
        "content": base64.b64encode(data).decode("ascii"),
    }
    try:
        # Apps Script trả về qua 1 lần chuyển hướng (302) — requests tự theo.
        r = requests.post(cfg["url"], json=payload, timeout=timeout)
    except requests.RequestException as e:
        return {"ok": False, "error": f"Không kết nối được Apps Script: {e}"}
    try:
        res = r.json()
    except ValueError:
        hint = ""
        if "accounts.google.com" in r.url or "ServiceLogin" in r.text[:2000]:
            hint = (" — Web app đang yêu cầu đăng nhập: khi Deploy hãy chọn 'Who has access: Anyone' "
                    "(xem google_drive/HUONG_DAN.md).")
        return {"ok": False, "error": f"Apps Script trả về không đúng định dạng (HTTP {r.status_code}){hint}"}
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error", "Lỗi không rõ từ Apps Script")}
    return res


def drive_button(data: bytes, filename: str, report: str, period: str | _dt.date | None = None,
                 key: str | None = None, convert: bool = True) -> None:
    """Nút 'Lưu lên Google Drive' (chỉ hiện khi đã cấu hình).

    report : tên thư mục báo cáo, vd 'Monthly Sales'
    period : kỳ báo cáo -> thư mục con 'yyyy-mm' (mặc định: tháng hiện tại)
    """
    if not is_configured():
        return
    if isinstance(period, (_dt.date, _dt.datetime)):
        period = period.strftime("%Y-%m")
    period = period or _dt.date.today().strftime("%Y-%m")
    folder = f"{report}/{period}"
    key = key or f"drive_{filename}"
    state_key = f"_drive_result_{key}"

    if st.button("Lưu lên Google Drive", key=key, icon=":material/add_to_drive:", width="stretch",
                 help=f"Lưu vào thư mục Drive: {folder}"
                      + (" (chuyển thành Google Sheets)" if convert else "")):
        with st.spinner("Đang lưu lên Google Drive..."):
            st.session_state[state_key] = save_to_drive(data, filename, folder, convert=convert)

    res = st.session_state.get(state_key)
    if res:
        if res.get("ok"):
            note = "" if res.get("converted", True) or not convert else \
                " (lưu dạng Excel — chưa bật Drive API trong Apps Script nên chưa chuyển thành Google Sheets)"
            st.success(f"Đã lưu **{res.get('name', filename)}** vào Drive: {folder}{note}. "
                       f"[Mở file]({res.get('url')})", icon=":material/cloud_done:")
        else:
            st.error(f"Lưu lên Drive thất bại: {res.get('error')}", icon=":material/cloud_off:")
