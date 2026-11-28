"""Tô màu gradient (RdYlGn_r, Purples, Greens, Blues...) giống hệt Styler.background_gradient của pandas, nhưng KHÔNG cần matplotlib.

pandas gọi matplotlib cho background_gradient (và pandas 3 đòi matplotlib >= 3.10.5). Ở đây ta tái tạo
đúng bảng màu ColorBrewer RdYlGn (11 mốc, nội suy 256 mức như matplotlib), cách chuẩn hoá vmin/vmax,
và quy tắc chọn màu chữ theo độ sáng (ngưỡng 0.408) của pandas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Bảng màu ColorBrewer (giống matplotlib), giá trị RGB 0-255
_CMAP_DATA = {
    "RdYlGn": [(165, 0, 38), (215, 48, 39), (244, 109, 67), (253, 174, 97), (254, 224, 139), (255, 255, 191),
               (217, 239, 139), (166, 217, 106), (102, 189, 99), (26, 152, 80), (0, 104, 55)],
    "Purples": [(252, 251, 253), (239, 237, 245), (218, 218, 235), (188, 189, 220), (158, 154, 200), (128, 125, 186),
                (106, 81, 163), (84, 39, 143), (63, 0, 125)],
    "Greens": [(247, 252, 245), (229, 245, 224), (199, 233, 192), (161, 217, 155), (116, 196, 118), (65, 171, 93),
               (35, 139, 69), (0, 109, 44), (0, 68, 27)],
    "Oranges": [(255, 245, 235), (254, 230, 206), (253, 208, 162), (253, 174, 107), (253, 141, 60), (241, 105, 19),
                (217, 72, 1), (166, 54, 3), (127, 39, 4)],
    "RdPu": [(255, 247, 243), (253, 224, 221), (252, 197, 192), (250, 159, 181), (247, 104, 161), (221, 52, 151),
             (174, 1, 126), (122, 1, 119), (73, 0, 106)],
    "Blues": [(247, 251, 255), (222, 235, 247), (198, 219, 239), (158, 202, 225), (107, 174, 214), (66, 146, 198),
              (33, 113, 181), (8, 81, 156), (8, 48, 107)],
    "Greys": [(255, 255, 255), (240, 240, 240), (217, 217, 217), (189, 189, 189), (150, 150, 150), (115, 115, 115),
              (82, 82, 82), (37, 37, 37), (0, 0, 0)],
}
_N = 256


def _lut(anchors: np.ndarray, n: int = _N) -> np.ndarray:
    xs = np.linspace(0, 1, n)
    grid = np.linspace(0, 1, len(anchors))
    return np.stack([np.interp(xs, grid, anchors[:, k]) for k in range(3)], axis=1)


_LUTS = {}
for _name, _rgb in _CMAP_DATA.items():
    _arr = np.array(_rgb) / 255.0
    _LUTS[_name] = _lut(_arr)
    _LUTS[_name + "_r"] = _lut(_arr[::-1])


def _to_hex(rgb) -> str:
    return "#" + "".join(format(round(float(v) * 255), "02x") for v in rgb)


def _luminance(rgb) -> float:
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def gradient_css(values, cmap: str = "RdYlGn_r", vmin: float | None = None, vmax: float | None = None,
                 text_color_threshold: float = 0.408, low: float = 0, high: float = 0) -> list[str]:
    """Trả về list CSS cho từng giá trị (dùng trong Styler.apply). Tham số giống Styler.background_gradient."""
    lut = _LUTS[cmap]
    v = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    smin = np.nanmin(v) if vmin is None else vmin
    smax = np.nanmax(v) if vmax is None else vmax
    rng = smax - smin
    lo, hi = smin - rng * low, smax + rng * high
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


def background_gradient(sty, cmap, subset, vmin=None, vmax=None, low=0, high=0):
    """Thay cho Styler.background_gradient(...) — cùng tham số, không cần matplotlib."""
    return sty.apply(lambda col: gradient_css(col, cmap, vmin, vmax, low=low, high=high), subset=subset)
