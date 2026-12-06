"""Upload file dùng chung.

- Mỗi "slot" là một file đầu vào (vd 'sales_ref' = Ref.xlsx). File đã upload được giữ trong phiên,
  nên chuyển qua trang khác rồi quay lại không phải upload lại; slot dùng chung giữa nhiều trang
  (Ref.xlsx cho Daily & Monthly) chỉ cần upload một lần.
- Đọc file giống notebook: pd.read_excel(...) / pd.read_csv(..., index_col=False).
"""
from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from core.icons import ms

CSV_ENCODINGS = ("utf-8", "utf-8-sig", "cp1258", "latin-1")


def _store() -> dict:
    return st.session_state.setdefault("_files", {})


@st.cache_data(show_spinner=False, max_entries=64)
def read_table_text(name: str, data: bytes, sheet_name=0, text_cols: tuple = ()) -> pd.DataFrame:
    """Như read_table nhưng đọc các cột trong text_cols (không phân biệt hoa thường) dạng chữ —
    giữ nguyên số account / profile ID dài (không bị đổi thành số thực, mất số 0 ở đầu)."""
    want = {c.lower() for c in text_cols}
    if name.lower().endswith(".csv"):
        head = read_table(name, data, sheet_name).columns
        dtype = {c: str for c in head if str(c).strip().lower() in want}
        last = None
        for enc in CSV_ENCODINGS:
            try:
                return pd.read_csv(io.BytesIO(data), index_col=False, encoding=enc, dtype=dtype)
            except UnicodeDecodeError as e:
                last = e
        raise ValueError(f"Không đọc được CSV: {last}")
    head = pd.read_excel(io.BytesIO(data), sheet_name=sheet_name, nrows=0).columns
    dtype = {c: str for c in head if str(c).strip().lower() in want}
    return pd.read_excel(io.BytesIO(data), sheet_name=sheet_name, dtype=dtype)


@st.cache_data(show_spinner=False, max_entries=64)
def read_table(name: str, data: bytes, sheet_name=0) -> pd.DataFrame:
    if name.lower().endswith(".csv"):
        last = None
        for enc in CSV_ENCODINGS:
            try:
                return pd.read_csv(io.BytesIO(data), index_col=False, encoding=enc)
            except UnicodeDecodeError as e:
                last = e
        raise ValueError(f"Không đọc được CSV: {last}")
    return pd.read_excel(io.BytesIO(data), sheet_name=sheet_name)


@st.cache_data(show_spinner=False, max_entries=64)
def sheet_names(data: bytes) -> list[str]:
    return pd.ExcelFile(io.BytesIO(data)).sheet_names


def file_slot(slot: str, label: str, help: str | None = None, required: bool = True,
              types=("xlsx", "xls", "csv")) -> tuple[str, bytes] | None:
    """Ô upload gọn: chưa có file -> hiện uploader; có rồi -> hiện tên file + nút đổi."""
    store = _store()
    tag = "" if required else " <span class='opt-tag'>tuỳ chọn</span>"
    st.markdown(f"<div class='slot-label'>{label}{tag}</div>", unsafe_allow_html=True)

    if slot in store:
        name, data = store[slot]
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(f"<div class='slot-file'>{ms('description', 17)} {name} <span>· {len(data)/1024:,.0f} KB</span></div>",
                    unsafe_allow_html=True)
        if c2.button("Đổi", key=f"chg_{slot}", help="Bỏ file này để upload file khác", width="stretch"):
            del store[slot]
            st.session_state[f"_ver_{slot}"] = st.session_state.get(f"_ver_{slot}", 0) + 1
            st.rerun()
        return name, data

    ver = st.session_state.get(f"_ver_{slot}", 0)
    up = st.file_uploader(label, type=list(types), key=f"up_{slot}_{ver}", help=help, label_visibility="collapsed")
    if up is not None:
        store[slot] = (up.name, up.getvalue())
        st.rerun()
    return None


def load_slot(slot_value: tuple[str, bytes] | None, sheet_name=0, label: str = "") -> pd.DataFrame | None:
    """Đọc DataFrame từ slot; hiện lỗi thân thiện nếu đọc không được."""
    if slot_value is None:
        return None
    name, data = slot_value
    try:
        return read_table(name, data, sheet_name)
    except Exception as e:  # noqa: BLE001
        st.error(f"Không đọc được file **{name}** {f'({label})' if label else ''}: {e}")
        st.stop()


def clear_all_files() -> None:
    _store().clear()
