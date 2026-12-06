"""Xuất Excel có định dạng cho mọi báo cáo.

to_excel_bytes({"Tên sheet": DataFrame hoặc Styler, ...}) -> bytes của file .xlsx

Sau khi pandas ghi dữ liệu (Styler giữ màu nền/màu chữ từng ô), file được định dạng thêm:
  - Header: màu nền/chữ lấy từ bảng trên web (table_styles của Styler); bảng thô dùng màu xanh của app.
  - Số: cột tỷ lệ -> 0.0% ; số nguyên -> #,##0 ; số lẻ -> #,##0.00 ; ngày -> yyyy-mm-dd (có giờ nếu có).
    Số đang lưu dạng chữ trong bảng báo cáo (vd '0.7037' sau fillna('')) được đổi lại thành số.
  - Viền ô, tự giãn độ rộng cột, cố định dòng header; bảng thô có AutoFilter; dòng tổng in đậm.
"""
from __future__ import annotations

import datetime as _dt
import io
import re

import numpy as np
import pandas as pd
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from pandas.io.formats.style import Styler

DEFAULT_HEADER_BG = "075985"     # xanh da trời đậm (theme app)
DEFAULT_HEADER_FG = "FFFFFF"
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TOTAL_LABELS = {"grand total", "tổng", "total", "tong"}
PCT_HINTS = ("%", "tỉ lệ", "tỷ lệ", "ti le", "ty le", "rate", "conversion", "→", "->", "achievement", "percent")
_NAMED = {"white": "FFFFFF", "black": "000000", "grey": "808080", "gray": "808080", "red": "FF0000"}


# ---------------------------------------------------------------- tiện ích màu
def _hex(color: str | None) -> str | None:
    if not color:
        return None
    c = str(color).strip().lower()
    if c in _NAMED:
        return _NAMED[c]
    m = re.fullmatch(r"#?([0-9a-f]{6})([0-9a-f]{2})?", c)
    if m:
        return m.group(1).upper()
    m = re.fullmatch(r"#?([0-9a-f]{3})", c)
    if m:
        return "".join(ch * 2 for ch in m.group(1)).upper()
    m = re.match(r"linear-gradient\(.*?(#[0-9a-f]{6})", c)
    return m.group(1)[1:].upper() if m else None


def _column_header_colors(sty: Styler) -> dict[int, str]:
    """Màu chữ header riêng từng cột (vd Sales Funnel: selector 'thead th.col3' -> color)."""
    out = {}
    for rule in (sty.table_styles or []):
        for m in re.finditer(r"th\.col(\d+)", str(rule.get("selector", ""))):
            for k, v in rule.get("props", []):
                if k == "color" and _hex(v):
                    out[int(m.group(1))] = _hex(v)
    return out


def _header_colors(sty: Styler) -> tuple[str, str]:
    """Lấy màu header từ table_styles của Styler (selector có 'th')."""
    bg, fg = None, None
    for rule in (sty.table_styles or []):
        sel = str(rule.get("selector", ""))
        if re.search(r"th\.col\d", sel):
            continue
        if "th" not in sel or "tbody" in sel or "td" in sel.replace("th", ""):
            continue
        for k, v in rule.get("props", []):
            if k in ("background-color", "background") and _hex(v):
                bg = bg or _hex(v)
            elif k == "color" and _hex(v):
                fg = fg or _hex(v)
    return bg or DEFAULT_HEADER_BG, fg or DEFAULT_HEADER_FG


# ---------------------------------------------------------------- nhận dạng kiểu cột
def _to_number(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return None if pd.isna(v) else float(v)
    if isinstance(v, str):
        t = v.strip().replace(",", "")
        if re.fullmatch(r"-?\d+(\.\d+)?([eE]-?\d+)?", t):
            return float(t)
    return None


def _col_kind(name, values) -> str:
    """'pct' | 'pct100' (0-100 kèm %) | 'int' | 'float' | 'date' | 'text'."""
    vals = [v for v in values if not (v is None or (isinstance(v, float) and np.isnan(v)) or (isinstance(v, str) and not v.strip()))]
    if not vals:
        return "text"
    if all(isinstance(v, (pd.Timestamp, _dt.datetime, _dt.date)) for v in vals):
        return "date"
    nums = [_to_number(v) for v in vals]
    if any(n is None for n in nums):
        return "text"
    label = " ".join(map(str, name)) if isinstance(name, tuple) else str(name)
    low = label.lower()
    tokens = re.split(r"[^0-9a-zà-ỹđ]+", low)
    if (any(t == "id" or (t.endswith("id") and len(t) > 2) for t in tokens)
            or any(w in low for w in ("account number", "acc number", "phone", "zip", "code", "số tài khoản"))):
        return "idnum"                      # mã số: không thêm dấu phân cách
    if any(h in low for h in PCT_HINTS) and not any(w in low for w in ("count", "số", "sum", "debt", "amount")):
        return "pct" if max(abs(n) for n in nums) <= 5 else "pct100"
    return "int" if all(float(n).is_integer() for n in nums) else "float"


NUMBER_FORMATS = {"pct": "0.0%", "pct100": '0.0"%"', "int": "#,##0", "float": "#,##0.00", "idnum": "0"}


# ---------------------------------------------------------------- định dạng 1 sheet
def _format_sheet(ws, df: pd.DataFrame, header_rows: int, index_cols: int, header_bg: str, header_fg: str,
                  is_report: bool, col_fg: dict | None = None) -> None:
    col_fg = col_fg or {}
    n_rows, n_cols = df.shape
    first_data_row = header_rows + 1
    total_cols = index_cols + n_cols

    # Header
    fill = PatternFill("solid", fgColor=header_bg)
    for r in range(1, header_rows + 1):
        for c in range(1, total_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.fill = fill
            cell.font = Font(bold=True, color=col_fg.get(c - index_cols - 1, header_fg))
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = BORDER
    ws.row_dimensions[header_rows].height = 32

    # Thân bảng: kiểu số theo cột
    kinds = []
    for j in range(n_cols):
        kinds.append(_col_kind(df.columns[j], df.iloc[:, j].tolist()))
    for i in range(n_rows):
        r = first_data_row + i
        for c in range(1, total_cols + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            j = c - index_cols - 1
            if j < 0:
                continue
            kind = kinds[j]
            if kind in NUMBER_FORMATS:
                if is_report and kind != "idnum" and isinstance(cell.value, str):   # '0.7037' -> 0.7037 (bảng báo cáo)
                    n = _to_number(cell.value)
                    if n is not None:
                        cell.value = n
                if isinstance(cell.value, (int, float)):
                    cell.number_format = NUMBER_FORMATS[kind]
                    cell.alignment = Alignment(horizontal="right")
            elif kind == "date" and isinstance(cell.value, (_dt.datetime, _dt.date)):
                has_time = isinstance(cell.value, _dt.datetime) and (cell.value.hour or cell.value.minute)
                cell.number_format = "yyyy-mm-dd hh:mm" if has_time else "yyyy-mm-dd"

        # Dòng tổng in đậm
        first = ws.cell(row=r, column=1).value
        if isinstance(first, str) and first.strip().lower() in TOTAL_LABELS:
            for c in range(1, total_cols + 1):
                cell = ws.cell(row=r, column=c)
                cell.font = Font(bold=True, color=cell.font.color.rgb if cell.font and cell.font.color and
                                 isinstance(cell.font.color.rgb, str) else None)

    # Độ rộng cột theo nội dung
    for c in range(1, total_cols + 1):
        longest = 0
        for r in range(1, min(ws.max_row, header_rows + 2000) + 1):
            v = ws.cell(row=r, column=c).value
            if v is None:
                continue
            if isinstance(v, float):
                s = f"{v:,.2f}"
            elif isinstance(v, (_dt.datetime, _dt.date)):
                s = "yyyy-mm-dd hh:mm" if isinstance(v, _dt.datetime) else "yyyy-mm-dd"
            else:
                s = str(v)
            longest = max(longest, max((len(x) for x in s.split("\n")), default=0) + (2 if r <= header_rows else 0))
        ws.column_dimensions[get_column_letter(c)].width = max(9, min(longest + 3, 48))

    ws.freeze_panes = ws.cell(row=first_data_row, column=1 + (index_cols if is_report else 0))
    if not is_report and n_rows:
        ws.auto_filter.ref = f"A{header_rows}:{get_column_letter(total_cols)}{header_rows + n_rows}"
    ws.sheet_view.showGridLines = not is_report
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


# ================================================================ Styler -> Excel giống bảng trên web
_BORDER_W = {1: "thin", 2: "medium"}


def _rgb(color, bg="FFFFFF"):
    """Màu CSS -> RRGGBB (trộn với nền trắng nếu có alpha). None nếu trong suốt/không đọc được."""
    if color is None:
        return None
    c = str(color).strip().lower().replace("!important", "").strip()
    if c in ("", "none", "transparent", "inherit", "initial"):
        return None
    if c in _NAMED:
        return _NAMED[c]
    if c.startswith("linear-gradient"):
        cols = re.findall(r"#[0-9a-f]{3,8}|rgba?\([^)]*\)", c)
        return _rgb(cols[0], bg) if cols else None
    alpha = 1.0
    m = re.fullmatch(r"#([0-9a-f]{6})([0-9a-f]{2})?", c)
    if m:
        rgb = [int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)]
        alpha = int(m.group(2), 16) / 255 if m.group(2) else 1.0
    else:
        m = re.fullmatch(r"#([0-9a-f]{3})", c)
        if m:
            rgb = [int(ch * 2, 16) for ch in m.group(1)]
        else:
            m = re.fullmatch(r"rgba?\(([^)]*)\)", c)
            if not m:
                return None
            parts = [p.strip() for p in m.group(1).split(",")]
            rgb = [int(float(p)) for p in parts[:3]]
            alpha = float(parts[3]) if len(parts) > 3 else 1.0
    base = [int(bg[i:i + 2], 16) for i in (0, 2, 4)]
    mix = [round(a * alpha + b * (1 - alpha)) for a, b in zip(rgb, base)]
    return "".join(f"{v:02X}" for v in mix)


def _side(spec):
    """'1px solid #ddd' -> Side; 'none' -> Side()."""
    s = str(spec).lower()
    if "none" in s or s.strip() in ("0", "0px"):
        return Side()
    w = re.search(r"(\d+(?:\.\d+)?)px", s)
    width = float(w.group(1)) if w else 1
    color = None
    for tok in re.findall(r"#[0-9a-f]{3,8}|rgba?\([^)]*\)|[a-z]+", s):
        color = _rgb(tok) or color
        if color:
            break
    return Side(style=_BORDER_W.get(int(round(width)), "thick" if width >= 3 else "thin"), color=color or "BFBFBF")


def _selector_matches(sel, el):
    """Bộ so khớp CSS tối giản cho các selector dùng trong báo cáo.

    el = dict(tag='th'|'td', section='thead'|'tbody', classes=set, pos=int (nth-child 1-based),
              row=int (1-based trong tbody), last=bool)
    Trả về: None (không khớp) | 'cell' | 'row' (rule áp lên <tr>, độ ưu tiên thấp hơn rule của ô)."""
    sel = sel.strip()
    if ":hover" in sel:
        return None
    parts = sel.split()
    if not parts:
        return None
    target = parts[-1]
    ancestors = parts[:-1]
    level = "cell"
    if re.match(r"^tr\b", target):              # 'tbody tr:nth-child(even)' -> áp lên dòng
        ancestors, target, level = parts, None, "row"
    for a in ancestors:
        tag = re.match(r"^[a-z]+", a)
        tag = tag.group(0) if tag else ""
        if tag in ("thead", "tbody") and tag != el["section"]:
            return None
        if tag == "tr":
            for pseudo in re.findall(r":([a-z-]+(?:\([^)]*\))?)", a):
                if not _pseudo_ok(pseudo, el["row"], el["last"]):
                    return None
    if target is not None:
        m = re.match(r"^([a-z]*)((?:\.[\w-]+)*)((?::[a-z-]+(?:\([^)]*\))?)*)$", target)
        if not m:
            return None
        tag, classes, pseudos = m.group(1), m.group(2), m.group(3)
        if tag and tag != el["tag"]:
            return None
        if tag == "" and not classes:
            return None
        for cl in filter(None, classes.split(".")):
            if cl not in el["classes"]:
                return None
        for pseudo in re.findall(r":([a-z-]+(?:\([^)]*\))?)", pseudos):
            if not _pseudo_ok(pseudo, el["pos"], False):
                return None
    elif el["section"] != "tbody":
        return None
    return level


def _pseudo_ok(pseudo, n, last):
    if pseudo == "last-child":
        return last
    if pseudo == "first-child":
        return n == 1
    m = re.match(r"nth-(?:child|of-type)\((\w+)\)", pseudo)
    if not m:
        return False
    arg = m.group(1)
    if arg == "even":
        return n % 2 == 0
    if arg == "odd":
        return n % 2 == 1
    return arg.isdigit() and int(arg) == n


def _css_for(rules, el):
    """Gộp props theo thứ tự cascade đơn giản: rule của <tr> trước, rule của ô sau."""
    row_props, cell_props = {}, {}
    for rule in rules:
        for sel in str(rule.get("selector", "")).split(","):
            lvl = _selector_matches(sel, el)
            if lvl:
                tgt = row_props if lvl == "row" else cell_props
                for k, v in rule.get("props", []):
                    tgt[str(k).strip().lower()] = str(v)
                break
    out = dict(row_props)
    if "background" in cell_props or "background-color" in cell_props:
        out.pop("background", None)
        out.pop("background-color", None)
    out.update(cell_props)
    return out


def _px_to_pt(v, default):
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(px|pt)?", str(v or ""))
    if not m:
        return default
    n = float(m.group(1))
    return round(n * 0.75, 1) if (m.group(2) or "px") == "px" else n


_NUM_RE = re.compile(r"^(?P<pre>[^\d\-]*?)(?P<num>-?[\d,]*\d(?:\.(?P<dec>\d+))?)(?P<suf>\D*)$")


def _number_format(value, shown):
    """Suy ra number_format Excel từ chuỗi hiển thị trên web. Trả về (giá trị số, format) hoặc None."""
    n = _to_number(value)
    if n is None:
        return None
    s = str(shown).strip()
    if s in ("-", "–") and n == 0:
        return n, "DASH"
    m = _NUM_RE.match(s)
    if not m:
        return None
    dec = len(m.group("dec") or "")
    pre, suf = m.group("pre"), m.group("suf").strip()
    num = m.group("num")
    body = ("0" if (abs(n) >= 1000 and "," not in num) else "#,##0") + ("." + "0" * dec if dec else "")
    shown_num = float(num.replace(",", ""))
    if suf.startswith("%"):
        if abs(n * 100 - shown_num) <= 0.6 * 10 ** -dec:
            return n, _quote(pre) + body + "%" + _quote(suf[1:])
        return n, _quote(pre) + body + '"%"' + _quote(suf[1:])
    return n, _quote(pre) + body + _quote(suf)


def _quote(t):
    t = (t or "").strip()
    return f'"{t}"' if t else ""


def _font_family(props, default="Arial"):
    fam = props.get("font-family")
    if not fam:
        return default
    for f in fam.split(","):
        f = f.strip().strip("'\"")
        if f.lower() in ("inter", "segoe ui", "calibri", "arial", "roboto", "tahoma", "verdana"):
            return {"inter": "Arial", "roboto": "Arial"}.get(f.lower(), f)
    return default


def _bar_color(props):
    bg = props.get("background", "")
    if "linear-gradient" in bg and "transparent" in bg:
        cols = re.findall(r"#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)", bg)
        return _rgb(cols[0]) if cols else None
    return None


def _styler_cells(sty: Styler, show_index: bool):
    """Dựng lưới ô (header + thân) kèm CSS hiệu lực cho từng ô, giống thứ tự hiển thị trên web."""
    sty._compute()
    tr = sty._translate(False, False)
    rules = list(sty.table_styles or [])
    table_props = {}
    for r in rules:
        if str(r.get("selector", "")).strip() == "":
            table_props.update({str(k).lower(): str(v) for k, v in r.get("props", [])
                                if str(k).lower() in ("font-family", "font-size", "color")})

    def visible(row):
        return [c for c in row if c.get("is_visible", True) and (show_index or c["type"] == "td"
                                                                   or "col_heading" in c.get("class", ""))]

    # ---- header: gộp dòng tên index (nếu có) vào ô góc
    head = [visible(r) for r in tr["head"]]
    head = [r for r in head if r]
    if len(head) >= 2 and all("col_heading" not in c.get("class", "") for c in head[-1]):
        names = head.pop()
        if names and head[0] and ("blank" in head[0][0].get("class", "") or "index_name" in head[0][0].get("class", "")):
            head[0][0] = dict(head[0][0], display_value=names[0].get("display_value", ""), value=names[0].get("value", ""),
                              **{"class": head[0][0].get("class", "") + " index_name"})
    if not show_index:
        head = [[c for c in r if "col_heading" in c.get("class", "")] for r in head]
        head = [r for r in head if r]
    if getattr(sty, "hide_columns_", None) and all(sty.hide_columns_):
        head = []

    body = [visible(r) for r in tr["body"]]
    body = [r for r in body if r]
    grid = []
    for hr in head:
        row = []
        for pos, c in enumerate(hr, 1):
            cls = set(c.get("class", "").split())
            el = dict(tag="th", section="thead", classes=cls, pos=pos, row=1, last=False)
            props = {**table_props, **_css_for(rules, el)}
            m = re.search(r"\bcol(\d+)\b", c.get("class", ""))
            if m and "col_heading" in cls:
                for k, v in sty.ctx_columns.get((0, int(m.group(1))), []):
                    props[k] = v
            row.append(dict(kind="th", value=c.get("display_value", c.get("value", "")), shown=None, props=props))
        grid.append(row)
    n_head = len(grid)
    for i, br in enumerate(body, 1):
        row = []
        for pos, c in enumerate(br, 1):
            cls = set(c.get("class", "").split())
            el = dict(tag=c["type"], section="tbody", classes=cls, pos=pos, row=i, last=i == len(body))
            props = {**table_props, **_css_for(rules, el)}
            rid = re.search(r"\brow(\d+)\b", c.get("class", ""))
            cid = re.search(r"\bcol(\d+)\b", c.get("class", ""))
            if c["type"] == "td" and rid and cid:
                for k, v in sty.ctx.get((int(rid.group(1)), int(cid.group(1))), []):
                    props[str(k).lower()] = str(v)
            elif rid:
                for k, v in sty.ctx_index.get((int(rid.group(1)), 0), []):
                    props[str(k).lower()] = str(v)
            row.append(dict(kind=c["type"], value=c.get("value"), shown=c.get("display_value", ""), props=props))
        grid.append(row)
    caption_props = {}
    for rule in rules:
        if str(rule.get("selector", "")).strip() == "caption":
            caption_props.update({str(k).lower(): str(v) for k, v in rule.get("props", [])})
    return grid, n_head, sty.caption, caption_props, table_props


def _write_styler(ws, sty: Styler, start_row: int, show_index: bool, widths: dict) -> tuple[int, int, int]:
    """Ghi 1 Styler từ dòng start_row. Trả về (dòng kế tiếp, dòng header cuối, số cột)."""
    grid, n_head, caption, cap_props, table_props = _styler_cells(sty, show_index)
    n_cols = max((len(r) for r in grid), default=0)
    r0 = start_row
    base_font = _font_family(table_props)
    base_size = max(9, min(_px_to_pt(table_props.get("font-size"), 10), 12))
    if caption:
        cell = ws.cell(row=r0, column=1, value=str(caption))
        size = max(11, min(_px_to_pt(cap_props.get("font-size"), 13), 18))
        weight = cap_props.get("font-weight", "bold")
        cell.font = Font(name=base_font, size=size, bold=weight in ("bold", "600", "700", "800", "900"),
                         color=_rgb(cap_props.get("color")) or "0F172A")
        align = cap_props.get("text-align", "center")
        if n_cols > 1:
            ws.merge_cells(start_row=r0, start_column=1, end_row=r0, end_column=n_cols)
        cell.alignment = Alignment(horizontal="left" if align == "left" else "center", vertical="center", indent=1 if
                                   _rgb(cap_props.get("background") or cap_props.get("background-color")) else 0)
        cap_bg = _rgb(cap_props.get("background") or cap_props.get("background-color"))
        if cap_bg:                              # tiêu đề dạng thanh màu (vd 'Performance ...' của Daily)
            for j in range(1, max(n_cols, 1) + 1):
                ws.cell(row=r0, column=j).fill = PatternFill("solid", fgColor=cap_bg)
        ws.row_dimensions[r0].height = size * 1.9
        r0 += 1

    bars = {}
    for i, row in enumerate(grid):
        r = r0 + i
        is_head = i < n_head
        for j, c in enumerate(row):
            p = c["props"]
            cell = ws.cell(row=r, column=j + 1)
            fmt = None
            if is_head:
                v = c["value"]
                txt = "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).replace("&nbsp;", "").strip()
                if p.get("text-transform") == "uppercase":
                    txt = txt.upper()
                cell.value = txt
            else:
                v, shown = c["value"], c["shown"]
                nf = _number_format(v, shown) if not isinstance(v, (bool, np.bool_)) else None
                if nf:
                    cell.value, fmt = nf
                elif isinstance(v, (pd.Timestamp, _dt.datetime, _dt.date)) and not pd.isna(v):
                    cell.value = v.to_pydatetime() if isinstance(v, pd.Timestamp) else v
                    fmt = "yyyy-mm-dd hh:mm" if isinstance(cell.value, _dt.datetime) and (cell.value.hour or cell.value.minute) else "yyyy-mm-dd"
                else:
                    s = "" if shown is None else str(shown)
                    cell.value = s if s.strip() else None
                c["fmt"] = fmt
                if fmt and fmt != "DASH":
                    cell.number_format = fmt
            # màu & chữ
            bar = _bar_color(p) if not is_head else None
            if bar:
                bars.setdefault(j + 1, [bar, []])[1].append(r)
            bg = None if bar else _rgb(p.get("background-color") or p.get("background"))
            if bg is None and bar:
                bg = _rgb(p.get("background-color"))
            if bg:
                cell.fill = PatternFill("solid", fgColor=bg)
            weight = p.get("font-weight", "bold" if c["kind"] == "th" else "normal")
            bold = weight in ("bold", "bolder", "600", "700", "800", "900")
            cell.font = Font(name=_font_family(p, base_font), size=max(9, min(_px_to_pt(p.get("font-size"), base_size), 14)),
                             bold=bold, italic=p.get("font-style") == "italic",
                             color=_rgb(p.get("color"), bg or "FFFFFF") or "1F2328")
            align = p.get("text-align", "center" if is_head else ("right" if fmt else "left"))
            align = {"start": "left", "end": "right", "justify": "left"}.get(align, align)
            if align not in ("left", "right", "center"):
                align = "left"
            cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=is_head)
            # viền
            sides = {}
            if "border" in p:
                s = _side(p["border"])
                sides = dict(left=s, right=s, top=s, bottom=s)
            for k in ("left", "right", "top", "bottom"):
                if f"border-{k}" in p:
                    sides[k] = _side(p[f"border-{k}"])
            if sides:
                cell.border = Border(**{k: sides.get(k, Side()) for k in ("left", "right", "top", "bottom")})
            # độ rộng cột
            if is_head and i < n_head - 1:
                need = 0                                   # tiêu đề nhóm (gộp nhiều cột) không quyết định độ rộng
            elif is_head:
                words = max((len(w) for w in str(cell.value or "").split()), default=0)
                need = max(round(words * 1.2) + 3, min(len(str(cell.value or "")), 18) + 2)
            else:
                need = len(str(c["shown"] if c["shown"] is not None else "")) + 3
                if bar:
                    need = max(need, 16)
            widths[j + 1] = max(widths.get(j + 1, 0), need)
        # zero hiển thị '-' : dùng format của các ô số khác cùng cột
    for j in range(n_cols):
        col_fmts = [g[j].get("fmt") for g in grid[n_head:] if j < len(g)]
        base = next((f for f in col_fmts if f and f != "DASH"), "#,##0")
        for i, g in enumerate(grid[n_head:]):
            if j < len(g) and g[j].get("fmt") == "DASH":
                ws.cell(row=r0 + n_head + i, column=j + 1).number_format = f'{base};-{base};"-"'
    # tiêu đề nhiều tầng (MultiIndex): gộp ô nhóm giống nhau liền kề; ô nhóm trống -> gộp dọc với ô bên dưới
    if n_head > 1:
        top = r0
        for i in range(n_head - 1):
            r = r0 + i
            vals = [ws.cell(row=r, column=j + 1).value for j in range(n_cols)]
            j = 0
            while j < n_cols:
                k = j
                while k + 1 < n_cols and vals[k + 1] == vals[j]:
                    k += 1
                if vals[j] in (None, ""):
                    for jj in range(j, k + 1):          # gộp dọc tới tầng cuối
                        low = ws.cell(row=r0 + n_head - 1, column=jj + 1)
                        ws.cell(row=r, column=jj + 1).value = low.value
                        ws.cell(row=r, column=jj + 1).fill = low.fill.copy()
                        ws.cell(row=r, column=jj + 1).font = low.font.copy()
                        ws.cell(row=r, column=jj + 1).border = low.border.copy()
                        ws.cell(row=r, column=jj + 1).alignment = low.alignment.copy()
                        ws.merge_cells(start_row=r, start_column=jj + 1, end_row=r0 + n_head - 1, end_column=jj + 1)
                elif k > j:
                    ws.merge_cells(start_row=r, start_column=j + 1, end_row=r, end_column=k + 1)
                j = k + 1
        del top
    # data bar (cột vẽ thanh trên web)
    for col, (color, rows) in bars.items():
        letter = get_column_letter(col)
        ws.conditional_formatting.add(f"{letter}{min(rows)}:{letter}{max(rows)}",
                                      DataBarRule(start_type="num", start_value=0, end_type="max",
                                                  color=color, showValue=True))
    # chiều cao dòng
    for i in range(len(grid)):
        r = r0 + i
        if i < n_head:
            lines = 1
            for j, c in enumerate(grid[i]):
                txt = str(ws.cell(row=r, column=j + 1).value or "")
                w = max(widths.get(j + 1, 10), 1)
                lines = max(lines, -(-len(txt) // int(w)) if txt else 1)
            ws.row_dimensions[r].height = max(30, 15 * lines + 10)
        else:
            ws.row_dimensions[r].height = 20
    return r0 + len(grid), r0 + n_head - 1, n_cols


def _finish_report_sheet(ws, widths, freeze_row):
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = max(8, min(w, 45))
    if freeze_row:
        ws.freeze_panes = ws.cell(row=freeze_row + 1, column=1)
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def to_excel_bytes(sheets: dict, index: bool = False) -> bytes:
    """sheets = {"Tên sheet": DataFrame | Styler | [Styler, Styler, ...]}.

    - Styler (bảng báo cáo): vẽ lại đúng như bảng trên web — tiêu đề, màu header, màu từng ô, dòng tổng,
      định dạng số y như chuỗi hiển thị (1,234.00 / 70.37% / '-'), thanh data bar, căn lề, viền.
    - Danh sách Styler: xếp các bảng nối tiếp nhau trên cùng 1 sheet (vd bảng KPI + ô KPI tháng).
    - DataFrame (dữ liệu thô): header màu app, định dạng số/ngày, AutoFilter, cố định header.
    """
    buf = io.BytesIO()
    raw_meta, report_sheets = [], []
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, obj in sheets.items():
            sheet = str(name)[:31]
            blocks = obj if isinstance(obj, (list, tuple)) else [obj]
            if all(isinstance(b, Styler) for b in blocks):
                pd.DataFrame().to_excel(writer, sheet_name=sheet)
                report_sheets.append((writer.sheets[sheet], blocks))
                continue
            df = obj.data if isinstance(obj, Styler) else obj
            obj.to_excel(writer, sheet_name=sheet, index=index)
            header_rows = df.columns.nlevels + (1 if (index and df.columns.nlevels > 1 and any(df.index.names)) else 0)
            index_cols = df.index.nlevels if index else 0
            is_styler = isinstance(obj, Styler)
            bg, fg = _header_colors(obj) if is_styler else (DEFAULT_HEADER_BG, DEFAULT_HEADER_FG)
            col_fg = _column_header_colors(obj) if is_styler else {}
            raw_meta.append((writer.sheets[sheet], df, header_rows, index_cols, bg, fg, is_styler, col_fg))
        for ws, df, hr, ic, bg, fg, is_report, col_fg in raw_meta:
            _format_sheet(ws, df, hr, ic, bg, fg, is_report, col_fg)
        for ws, blocks in report_sheets:
            widths, row, freeze = {}, 1, None
            for k, sty in enumerate(blocks):
                show_index = index and not all(getattr(sty, "hide_index_", [False]))
                row, head_end, _ = _write_styler(ws, sty, row, show_index, widths)
                if k == 0 and len(blocks) == 1:
                    freeze = head_end
                row += 2
            _finish_report_sheet(ws, widths, freeze)
    return buf.getvalue()
