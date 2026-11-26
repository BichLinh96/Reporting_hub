"""Xuất DataFrame ra Excel (mỗi bảng một sheet)."""
from __future__ import annotations

import io

import pandas as pd
from pandas.io.formats.style import Styler


def to_excel_bytes(sheets: dict[str, pd.DataFrame | Styler], index: bool = False) -> bytes:
    """sheets = {"Tên sheet": DataFrame hoặc Styler}. Giống df.to_excel(writer, sheet_name=..., index=False)."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, obj in sheets.items():
            obj.to_excel(writer, sheet_name=str(name)[:31], index=index)
    return buf.getvalue()
