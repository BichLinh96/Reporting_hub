"""Chuyển theme Light / Dark.

Streamlit chưa có API đổi theme từ code, nên ta đặt lại cấu hình theme rồi chạy lại trang
(cách làm phổ biến trong cộng đồng). Cấu hình theme là chung cho cả server: khi chạy local
một người dùng thì không vấn đề gì; nếu nhiều người dùng chung một server, mỗi lần ai đó chuyển
theme, người khác có thể thấy đổi theo ở lần tải trang sau.
"""
import streamlit as st

THEMES = {
    "light": {"base": "light", "primaryColor": "#0284C7", "backgroundColor": "#F0F9FF",
              "secondaryBackgroundColor": "#E0F2FE", "textColor": "#0C1E33"},
    "dark": {"base": "dark", "primaryColor": "#38BDF8", "backgroundColor": "#0B1220",
             "secondaryBackgroundColor": "#16233A", "textColor": "#E2E8F0"},
}


def current_mode() -> str:
    return "dark" if st.session_state.get("theme_dark", False) else "light"


def apply_theme() -> str:
    """Gọi ở đầu app.py. Trả về 'light' | 'dark'."""
    mode = current_mode()
    want = THEMES[mode]
    if any(st._config.get_option(f"theme.{k}") != v for k, v in want.items()):
        for k, v in want.items():
            st._config.set_option(f"theme.{k}", v)
        st.rerun()
    return mode


def theme_toggle() -> None:
    """Nút gạt hiện ở góc phải thanh menu."""
    with st.container(key="theme_toggle_box"):
        st.toggle(":material/dark_mode: Dark", key="theme_dark")
