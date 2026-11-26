"""Tô màu gradient 'RdYlGn_r' giống hệt Styler.background_gradient của pandas, nhưng KHÔNG cần matplotlib.

pandas gọi matplotlib cho background_gradient (và pandas 3 đòi matplotlib >= 3.10.5). Ở đây ta tái tạo
đúng bảng màu ColorBrewer RdYlGn (11 mốc, nội suy 256 mức như matplotlib), cách chuẩn hoá vmin/vmax,
và quy tắc chọn màu chữ theo độ sáng (ngưỡng 0.408) của pandas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_RDYLGN = np.array([(165, 0, 38), (215, 48, 39), (244, 109, 67), (253, 174, 97), (254, 224, 139), (255, 255, 191),
                    (217, 239, 139), (166, 217, 106), (102, 189, 99), (26, 152, 80), (0, 104, 55)]) / 255.0
_N = 256


def _lut(anchors: np.ndarray, n: int = _N) -> np.ndarray:
    xs = np.linspace(0, 1, n)
    grid = np.linspace(0, 1, len(anchors))
    return np.stack([np.interp(xs, grid, anchors[:, k]) for k in range(3)], axis=1)


_LUTS = {"RdYlGn": _lut(_RDYLGN), "RdYlGn_r": _lut(_RDYLGN[::-1])}


def _to_hex(rgb) -> str:
    return "#" + "".join(format(round(float(v) * 255), "02x") for v in rgb)


def _luminance(rgb) -> float:
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def gradient_css(values, cmap: str = "RdYlGn_r", vmin: float | None = None, vmax: float | None = None,
                 text_color_threshold: float = 0.408) -> list[str]:
    """Trả về list CSS cho từng giá trị (dùng trong Styler.apply)."""
    lut = _LUTS[cmap]
    v = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    lo = np.nanmin(v) if vmin is None else vmin
    hi = np.nanmax(v) if vmax is None else vmax
    out = []
    for x in v:
        if np.isnan(x):
            rgb = (0.0, 0.0, 0.0)          # màu "bad" của matplotlib (trong suốt) -> pandas ra #000000
        else:
            t = 0.0 if hi == lo else (x - lo) / (hi - lo)
            i = int(np.clip(np.floor(t * _N), 0, _N - 1)) if t < 1 else _N - 1
            rgb = lut[i]
        text = "#f1f1f1" if _luminance(rgb) < text_color_threshold else "#000000"
        out.append(f"background-color: {_to_hex(rgb)};color: {text};")
    return out
