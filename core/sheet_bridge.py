"""Gửi dữ liệu vào Google Sheet Check unmapped qua web app Apps Script (Code.gs, mục PHẦN 2b).

Cấu hình (Streamlit Cloud: App settings → Secrets; local: .streamlit/secrets.toml):
    [unmapped]
    sheet_url  = "https://docs.google.com/spreadsheets/d/XXXX/edit"   # link mở Sheet
    webapp_url = "https://script.google.com/macros/s/XXXX/exec"       # web app của Code.gs (để tải dữ liệu lên)
    token      = "giống CFG.WEBAPP_TOKEN trong Code.gs"
Chỉ có sheet_url -> trang chỉ hiện nút mở Sheet; đủ cả 3 -> hiện thêm phần tải dữ liệu lên Sheet.
"""
from __future__ import annotations

import datetime as dt
import math

import pandas as pd
import requests
import streamlit as st


def config() -> dict:
    try:
        cfg = st.secrets.get("unmapped") or {}
    except Exception:  # noqa: BLE001 - chưa có file secrets
        cfg = {}
    return {k: str(cfg.get(k, "")).strip() for k in ("sheet_url", "webapp_url", "token")}


def can_upload(cfg: dict) -> bool:
    return bool(cfg.get("webapp_url") and cfg.get("token"))


def _json(r: requests.Response) -> dict:
    try:
        return r.json()
    except ValueError:
        hint = ""
        if "accounts.google.com" in r.url or "ServiceLogin" in r.text[:2000]:
            hint = " — web app đang yêu cầu đăng nhập: khi Deploy chọn 'Who has access: Anyone'"
        return {"ok": False, "error": f"Web app trả về không đúng định dạng (HTTP {r.status_code}){hint}"}


def sheet_info(cfg: dict, timeout: int = 30) -> dict:
    try:
        r = requests.get(cfg["webapp_url"], params={"token": cfg["token"]}, timeout=timeout)
    except requests.RequestException as e:
        return {"ok": False, "error": f"Không kết nối được web app: {e}"}
    return _json(r)


def _cell(v):
    """Giá trị pandas -> JSON (ngày -> 'YYYY-MM-DD', trống -> '')."""
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    if isinstance(v, (pd.Timestamp, dt.datetime, dt.date)):
        if pd.isna(v):
            return ""
        return v.strftime("%Y-%m-%d")
    if hasattr(v, "item"):                       # numpy scalar
        v = v.item()
        if isinstance(v, float) and math.isnan(v):
            return ""
    return v


def to_rows(df: pd.DataFrame) -> list[dict]:
    rows = []
    for rec in df.to_dict("records"):
        row = {str(k).strip(): _cell(v) for k, v in rec.items()}
        if any(str(v).strip() for v in row.values()):
            rows.append(row)
    return rows


def append_rows(cfg: dict, df: pd.DataFrame, timeout: int = 120) -> dict:
    payload = {"token": cfg["token"], "action": "append", "rows": to_rows(df)}
    try:
        r = requests.post(cfg["webapp_url"], json=payload, timeout=timeout)
    except requests.RequestException as e:
        return {"ok": False, "error": f"Không kết nối được web app: {e}"}
    return _json(r)
