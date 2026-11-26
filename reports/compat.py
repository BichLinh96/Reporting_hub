"""Giúp code chạy giống nhau trên pandas 2.x và 3.x.

pandas 3 đổi 2 điểm ảnh hưởng tới logic notebook:
  1. Cột chữ có dtype 'str' (không còn 'object'), và astype(str) giữ NaN là NaN (pandas 2: thành chữ 'nan').
  2. Không cho fillna('') / gán chuỗi vào cột số (pandas 2 tự đổi cột sang object).
Các hàm dưới đây tái tạo đúng hành vi pandas 2 để kết quả báo cáo không đổi.
"""
import pandas as pd


def to_str(s: pd.Series) -> pd.Series:
    """Giống s.astype(str) của pandas 2 (NaN -> 'nan')."""
    return s.map(str).astype(object)


def is_text(s: pd.Series) -> bool:
    """Cột chữ: object (pandas 2) hoặc str (pandas 3)."""
    return s.dtype == 'object' or pd.api.types.is_string_dtype(s.dtype)


def fillna_blank(df: pd.DataFrame) -> pd.DataFrame:
    """Giống df.fillna('') của pandas 2: cột có ô trống được đổi sang object rồi điền ''."""
    df = df.copy()
    for c in df.columns:
        if df[c].isna().any():
            df[c] = df[c].astype(object).where(df[c].notna(), '')
    return df


def blank_col(index) -> pd.Series:
    """Cột rỗng '' kiểu object (để sau đó gán số vào được)."""
    return pd.Series('', index=index, dtype=object)
