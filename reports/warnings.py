"""Cấu trúc cảnh báo chung: logic trả về danh sách cảnh báo, giao diện quyết định cách hiển thị."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class ReportWarning:
    title: str
    detail: str = ""
    data: pd.DataFrame | pd.Series | None = None
    level: str = "warning"          # "warning" | "error" | "info"
    export_name: str | None = None  # có -> hiện nút tải Excel cho bảng cảnh báo


@dataclass
class WarningLog:
    items: list[ReportWarning] = field(default_factory=list)

    def add(self, *args, **kwargs) -> None:
        self.items.append(ReportWarning(*args, **kwargs))

    def __len__(self) -> int:
        return len(self.items)
