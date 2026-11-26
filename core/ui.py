"""Thành phần giao diện dùng chung: CSS, tiêu đề trang, khối cảnh báo, nút tải."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.export import to_excel_bytes
from core.icons import icon_badge, ms  # noqa: F401

PRIMARY = "#0284C7"
CHART_COLORS = ["#0284C7", "#38BDF8", "#0C4A6E", "#F59E0B", "#14B8A6", "#E11D48", "#7DD3FC", "#64748B"]

# ---------------- Bảng màu 2 theme ----------------
THEME_VARS = {
    "light": {
        "page_grad": "radial-gradient(1200px 380px at 85% -60px, rgba(56,189,248,.28), transparent 70%),"
                     " linear-gradient(180deg, #DDF1FD 0px, #EEF8FE 260px, #F6FBFF 100%)",
        "card": "#FFFFFF", "card_soft": "rgba(255,255,255,.92)", "line": "#D6E9F5", "ink": "#0C1E33",
        "muted": "#5B7083", "title": "#0C4A6E", "tab_sel": "#FFFFFF", "slot_bg": "linear-gradient(90deg,#E0F2FE,#F0F9FF)",
        "slot_ink": "#0C4A6E", "chip_bg": "#F0F9FF", "shadow": "rgba(2,132,199,.08)", "paper": "#FFFFFF",
        "metric_val": "#0C4A6E",
    },
    "dark": {
        "page_grad": "radial-gradient(1100px 420px at 85% -80px, rgba(14,165,233,.22), transparent 70%),"
                     " linear-gradient(180deg, #0A1324 0px, #0B1220 300px, #090F1C 100%)",
        "card": "#111C2E", "card_soft": "rgba(17,28,46,.92)", "line": "#1F3150", "ink": "#E2E8F0",
        "muted": "#94A3B8", "title": "#7DD3FC", "tab_sel": "#111C2E", "slot_bg": "linear-gradient(90deg,#0C2A44,#102238)",
        "slot_ink": "#BAE6FD", "chip_bg": "#0F2236", "shadow": "rgba(0,0,0,.35)", "paper": "#F8FAFC",
        "metric_val": "#E0F2FE",
    },
}

# Màu nhấn theo nhóm (thẻ báo cáo, nhãn) và theo vị trí (thẻ số liệu)
SECTION_COLORS = {
    "Sales": ("#0284C7", "#E0F2FE"),
    "Nego": ("#7C3AED", "#EDE9FE"),
    "Audit SIF": ("#D97706", "#FEF3C7"),
    "Check data": ("#059669", "#D1FAE5"),
    "Dashboard": ("#0EA5E9", "#E0F2FE"),
}
METRIC_ACCENTS = ["#0284C7", "#7C3AED", "#059669", "#D97706", "#E11D48"]

GLOBAL_CSS = """
<style>
:root {
  --sky-900:#0C4A6E; --sky-800:#075985; --sky-700:#0369A1; --sky-600:#0284C7; --sky-500:#0EA5E9;
  --sky-400:#38BDF8; --sky-200:#BAE6FD; --sky-100:#E0F2FE; --sky-50:#F0F9FF;
  --card:%(card)s; --card-soft:%(card_soft)s; --line:%(line)s; --ink:%(ink)s; --muted:%(muted)s; --title:%(title)s;
  --shadow:%(shadow)s; --paper:%(paper)s;
}
html, body, [class*="css"] { font-family: 'Segoe UI', 'Inter', system-ui, -apple-system, sans-serif; }

.stApp { background: %(page_grad)s !important; }
.block-container { padding-top: 5.4rem; padding-bottom: 5rem; max-width: 1400px; }
footer { visibility: hidden; }
.app-footer { position: fixed; left: 0; right: 0; bottom: 0; z-index: 999;
  height: 48px; display: flex; align-items: center; justify-content: center;
  background: linear-gradient(90deg, #075985 0%%, #0284C7 45%%, #0369A1 100%%);
  border-top: 3px solid #38BDF8;
  color: #FFFFFF; font-size: 14px; font-weight: 800; letter-spacing: .5px;
  text-shadow: 0 1px 2px rgba(3,105,161,.55);
  box-shadow: 0 -4px 18px rgba(2,132,199,.35); }

/* ===== Thanh menu: navy đậm nổi bật + vạch sáng xanh ===== */
header[data-testid="stHeader"] {
  background: linear-gradient(90deg, #081A33 0%%, #0F2B55 45%%, #1E3A8A 100%%) !important;
  border-bottom: 3px solid transparent;
  border-image: linear-gradient(90deg, #38BDF8, #22D3EE, #A78BFA) 1;
  box-shadow: 0 6px 22px rgba(8,26,51,.35); height: 3.7rem; }
header[data-testid="stHeader"] * { color: #FFFFFF !important; }
header[data-testid="stHeader"] svg { fill: #FFFFFF; }
[data-testid="stTopNavSection"] { border-radius: 999px !important; padding: 4px 14px !important; transition: background .15s; }
[data-testid="stTopNavSection"]:hover, [data-testid="stTopNavSection"][aria-expanded="true"] { background: rgba(56,189,248,.22) !important; }
[data-testid="stTopNavSection"] p { font-weight: 600; letter-spacing: .2px; }
[data-testid="stTopNavSection"]:focus, [data-testid="stTopNavSection"]:focus-visible { outline: none !important; box-shadow: none !important; }
[data-testid="stTopNavLink"] { border-radius: 999px !important; }
[data-testid="stHeaderLogo"], header img { height: 2.4rem !important; max-width: 240px !important; }

/* Nút chuyển theme: đặt nổi ở góc phải thanh menu */
.st-key-theme_toggle_box { position: fixed !important; top: 14px; right: 64px; z-index: 1000002; width: auto !important;
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.25); border-radius: 999px; padding: 2px 12px 2px 8px; }
.st-key-theme_toggle_box * { color: #FFFFFF !important; }
.st-key-theme_toggle_box label p { font-weight: 600; font-size: 13px; }

/* ===== Tiêu đề trang ===== */
.page-hero { position: relative; overflow: hidden;
  background: linear-gradient(115deg, #0369A1 0%%, #0284C7 40%%, #38BDF8 100%%);
  border-radius: 18px; padding: 24px 30px; margin: 0 0 20px 0; color: #fff; box-shadow: 0 10px 30px rgba(2,132,199,.25); }
.page-hero::before, .page-hero::after { content:""; position:absolute; border-radius:50%%; background: rgba(255,255,255,.12); }
.page-hero::before { width: 260px; height: 260px; right: -60px; top: -120px; }
.page-hero::after  { width: 160px; height: 160px; right: 160px; bottom: -110px; background: rgba(255,255,255,.08); }
.page-hero .eyebrow { display:inline-block; font-size: 11px; letter-spacing: 1.6px; text-transform: uppercase; font-weight: 700;
  background: rgba(255,255,255,.18); padding: 3px 10px; border-radius: 999px; }
.page-hero h1 { color:#fff !important; font-size: 28px; font-weight: 800; margin: 8px 0 4px 0; padding: 0; }
.page-hero p { margin: 0; opacity: .92; font-size: 14px; color: #fff; }

.block-title { font-size: 12.5px; font-weight: 800; letter-spacing: 1.2px; text-transform: uppercase;
  color: var(--title); border-left: 4px solid var(--sky-500); padding-left: 9px; margin: 6px 0 12px 0; }

/* Khung có viền -> thẻ */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {
  background: var(--card-soft); border-color: var(--line) !important; box-shadow: 0 2px 10px var(--shadow); }
[data-testid="stExpander"] details { background: var(--card); border-color: var(--line) !important; border-radius: 12px; }

/* ===== Thẻ số liệu: mỗi vị trí một màu ===== */
[data-testid="stMetric"] { background: var(--card); border: 1px solid var(--line) !important; border-left: 5px solid var(--accent, #0EA5E9) !important;
  border-radius: 14px !important; padding: 14px 16px !important; box-shadow: 0 3px 12px var(--shadow);
  background-image: linear-gradient(135deg, color-mix(in srgb, var(--accent, #0EA5E9) 10%%, transparent), transparent 55%%); }
[data-testid="stMetricLabel"] p { color: var(--muted) !important; font-weight: 600; font-size: 13px !important; }
[data-testid="stMetricValue"] { color: %(metric_val)s !important; font-weight: 700; font-size: 28px !important; }
%(metric_rules)s

/* Tabs */
[data-baseweb="tab-list"] { gap: 4px; border-bottom: 2px solid var(--line); }
[data-baseweb="tab"] { background: transparent; border-radius: 10px 10px 0 0 !important; padding: 8px 14px !important; }
[data-baseweb="tab"][aria-selected="true"] { background: %(tab_sel)s; }
[data-baseweb="tab"][aria-selected="true"] p { color: var(--sky-500) !important; font-weight: 700; }
[data-baseweb="tab-highlight"] { background-color: var(--sky-500) !important; height: 3px !important; }

/* Ô upload */
.slot-label { font-size: 13px; font-weight: 700; color: var(--ink); margin: 2px 0 4px 0; }
.opt-tag { font-size: 10.5px; font-weight: 600; color: var(--sky-500); background: %(chip_bg)s; border-radius: 999px; padding: 1px 8px; margin-left: 6px; }
.slot-file { background: %(slot_bg)s; border: 1px solid var(--line); color: %(slot_ink)s; border-radius: 10px; padding: 8px 12px;
  font-size: 13px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.slot-file span { color: var(--sky-500); font-weight: 400; }
[data-testid="stFileUploaderDropzone"] { background: var(--card); border: 1.5px dashed var(--sky-400) !important; border-radius: 12px; }

/* ===== Thẻ báo cáo trang Tổng quan: màu theo nhóm ===== */
.rcard { --accent:#0284C7; --tint:#E0F2FE; position: relative; overflow: hidden; border: 1px solid var(--line);
  border-top: 5px solid var(--accent); border-radius: 16px; padding: 18px 18px 8px 18px; background: var(--card);
  min-height: 196px; box-shadow: 0 4px 16px var(--shadow); transition: transform .15s, box-shadow .15s; }
.rcard::after { content:""; position:absolute; right:-40px; top:-40px; width:130px; height:130px; border-radius:50%%;
  background: var(--accent); opacity:.08; }
.rcard:hover { transform: translateY(-3px); box-shadow: 0 12px 26px color-mix(in srgb, var(--accent) 28%%, transparent); }
.rcard .icon-badge { position: relative; z-index: 1; }
.rcard .tag { float: right; position: relative; z-index: 1; font-size: 10.5px; font-weight: 700; color: #fff; background: var(--accent);
  border-radius: 999px; padding: 2px 9px; letter-spacing: .3px; }
.rcard h3 { font-size: 16px; margin: 10px 0 4px 0; color: var(--ink) !important; padding: 0; }
.rcard p { font-size: 13px; color: var(--muted); margin: 0 0 8px 0; min-height: 36px; }
.rcard .chip { display:inline-block; font-size: 11px; color: var(--accent); background: color-mix(in srgb, var(--accent) 10%%, transparent);
  border: 1px solid color-mix(in srgb, var(--accent) 25%%, transparent); border-radius:999px; padding: 1px 9px; margin: 0 4px 6px 0; }
.section-chip { display:inline-block; font-size: 12px; font-weight: 700; color: #fff; background: var(--sky-600);
  border-radius: 999px; padding: 3px 12px; margin: 10px 0 10px 0; letter-spacing: .4px; }

/* Bảng báo cáo HTML: nền giấy sáng (giữ đúng màu bảng như notebook ở cả 2 theme) */
.report-scroll { overflow-x: auto; background: var(--paper); color: #0C1E33; border: 1px solid var(--line); border-radius: 14px;
  padding: 14px 16px; box-shadow: 0 3px 12px var(--shadow); margin-bottom: 14px; }
.report-scroll table { margin-bottom: 4px; }
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }

/* ===== Icon mẫu B ===== */
.icon-badge { display:flex; align-items:center; justify-content:center; }
.page-hero { display:flex; align-items:center; gap:18px; }
.page-hero .hero-icon { flex:none; width:62px; height:62px; border-radius:18px; display:flex; align-items:center; justify-content:center;
  background: linear-gradient(135deg, rgba(255,255,255,.32), rgba(255,255,255,.12)); border:1px solid rgba(255,255,255,.35);
  box-shadow: 0 8px 20px rgba(3,105,161,.35); position:relative; z-index:1; }
/* icon trong thẻ số liệu: ô màu đặc theo vị trí thẻ */
[data-testid="stMetricLabel"] span[role="img"] { background: linear-gradient(135deg, var(--accent, #0284C7), color-mix(in srgb, var(--accent, #0284C7) 60%%, white));
  color:#FFFFFF !important; border-radius:8px; padding:5px; font-size:17px !important; margin-right:6px; vertical-align: middle !important;
  font-variation-settings:'FILL' 1; box-shadow: 0 3px 8px color-mix(in srgb, var(--accent, #0284C7) 35%%, transparent); }
/* icon đặc trong menu, tab, nút, expander */
header [data-testid="stIconMaterial"], [data-baseweb="tab"] [data-testid="stIconMaterial"],
[data-testid="stExpander"] summary [data-testid="stIconMaterial"], [data-testid="stPageLink"] [data-testid="stIconMaterial"],
[data-baseweb="popover"] [data-testid="stIconMaterial"], button [data-testid="stIconMaterial"],
header span[role="img"], [data-baseweb="tab"] span[role="img"], [data-testid="stExpander"] summary span[role="img"],
[data-baseweb="popover"] span[role="img"] { font-variation-settings:'FILL' 1; }
[data-baseweb="tab"] [data-testid="stIconMaterial"], [data-baseweb="tab"] span[role="img"] { color: var(--sky-500); }
[data-testid="stMetricLabel"] p { display:flex; align-items:center; }
[data-testid="stPageLink"] [data-testid="stIconMaterial"] { color: var(--sky-500); }
</style>
"""


def inject_css(mode: str = "light") -> None:
    v = dict(THEME_VARS[mode])
    v["metric_rules"] = "\n".join(
        f'[data-testid="stColumn"]:nth-child({i + 1}) [data-testid="stMetric"] {{ --accent: {c}; }}'
        for i, c in enumerate(METRIC_ACCENTS))
    st.html(GLOBAL_CSS % v)


def render_footer() -> None:
    st.html('<div class="app-footer">Copyright © 2026 by LinhLu - Audit</div>')


def page_header(title: str, subtitle: str = "", eyebrow: str = "", icon: str | None = None) -> None:
    badge = (f"<div class='hero-icon'>{ms(icon, 30, '#FFFFFF')}</div>") if icon else ""
    st.html(f"""<div class="page-hero">{badge}<div><div class="eyebrow">{eyebrow}</div>
        <h1>{title}</h1><p>{subtitle}</p></div></div>""")


def block_title(text: str) -> None:
    st.markdown(f"<div class='block-title'>{text}</div>", unsafe_allow_html=True)


def show_html(html: str) -> None:
    st.html(f"<div class='report-scroll'>{html}</div>")


def download(label: str, data: bytes, file_name: str, key: str | None = None, primary: bool = False) -> None:
    st.download_button(label, data=data, file_name=file_name, key=key or file_name, icon=":material/download:",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       type="primary" if primary else "secondary", width="stretch")


ICONS = {"error": ":material/error:", "warning": ":material/warning:", "info": ":material/info:"}
_ORDER = {"error": 0, "warning": 1, "info": 2}


def _counts(warn_log):
    n_err = sum(w.level == "error" for w in warn_log.items)
    n_warn = sum(w.level == "warning" for w in warn_log.items)
    n_info = sum(w.level == "info" for w in warn_log.items)
    return n_err, n_warn, n_info


def warn_tab_label(warn_log) -> str:
    n_err, n_warn, _ = _counts(warn_log)
    return f":material/warning: Cảnh báo ({n_err + n_warn})" if n_err + n_warn else ":material/check_circle: Cảnh báo (0)"


def warnings_banner(warn_log) -> None:
    """Một dòng tóm tắt phía trên báo cáo."""
    n_err, n_warn, n_info = _counts(warn_log)
    parts = []
    if n_err:
        parts.append(f"**{n_err} lỗi cần xử lý**")
    if n_warn:
        parts.append(f"**{n_warn} cảnh báo**")
    if n_info:
        parts.append(f"{n_info} ghi chú")
    if not parts:
        st.success("Không có cảnh báo nào — dữ liệu sạch.", icon=":material/check_circle:")
        return
    msg = " · ".join(parts) + " — xem chi tiết ở tab **Cảnh báo** bên dưới."
    titles = [w.title for w in sorted(warn_log.items, key=lambda w: _ORDER[w.level]) if w.level == "error"]
    if titles:
        msg += "  \n" + "  \n".join(f"• {t}" for t in titles)
    (st.error if n_err else st.warning if n_warn else st.info)(msg, icon=ICONS["error" if n_err else "warning" if n_warn else "info"])


def warnings_panel(warn_log, key_prefix: str) -> None:
    """Danh sách đầy đủ các cảnh báo (giữ chức năng warning của notebook).

    Mỗi cảnh báo là một dòng; bấm vào để xem bảng dữ liệu chi tiết và tải về.
    """
    items = sorted(warn_log.items, key=lambda w: _ORDER.get(w.level, 3))
    if not items:
        st.success("Không có cảnh báo nào — dữ liệu sạch.", icon=":material/check_circle:")
        return
    for i, w in enumerate(items):
        data = w.data
        if data is not None and isinstance(data, pd.Series):
            data = data.to_frame()
        has_data = data is not None and len(data)
        if not has_data:
            fn = {"error": st.error, "warning": st.warning, "info": st.info}[w.level]
            fn(f"**{w.title}**" + (f"  \n{w.detail}" if w.detail else ""), icon=ICONS[w.level])
            continue
        with st.expander(f"{ICONS[w.level]} **{w.title}**", expanded=(w.level == "error" and len(items) == 1)):
            if w.detail:
                st.caption(w.detail)
            st.dataframe(data.astype(str), hide_index=True, width="stretch", height=min(38 + 35 * len(data), 360))
            if w.export_name:
                st.download_button(f"Tải {w.export_name}.xlsx", to_excel_bytes({w.export_name: data}), icon=":material/download:",
                                   file_name=f"{w.export_name}.xlsx", key=f"{key_prefix}_w{i}")


def need_files(missing: list[str]) -> None:
    st.info("Upload đủ file bắt buộc để chạy báo cáo: **" + "**, **".join(missing) + "**", icon=":material/upload_file:")
    st.stop()


def lines(text: str) -> list[str]:
    """Text area -> list (mỗi dòng một giá trị, bỏ dòng trống, bỏ dấu phẩy/nháy thừa)."""
    out = []
    for raw in (text or "").splitlines():
        v = raw.split("#")[0].strip().strip(",").strip().strip('"').strip("'").strip()
        if v:
            out.append(v)
    return out


def remember(name: str, summary: dict) -> None:
    """Lưu tóm tắt kết quả để trang Tổng quan hiển thị."""
    st.session_state.setdefault("_summaries", {})[name] = summary


def init(key: str, value) -> str:
    """Đặt giá trị mặc định cho ô tham số (giữ được khi chuyển trang). Trả về key để truyền vào widget."""
    if key not in st.session_state:
        st.session_state[key] = value
    return key


def chart_layout(fig, height: int = 420):
    """Khung biểu đồ Plotly thống nhất theo theme xanh da trời."""
    dark = st.session_state.get("theme_dark", False)
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Segoe UI, Arial", size=12, color="#CBD5E1" if dark else "#334155"),
                      title_font=dict(size=14, color="#7DD3FC" if dark else "#0C4A6E"), legend_title_text="",
                      colorway=CHART_COLORS)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#1F3150" if dark else "#DCEEFA")
    return fig


def stem(file_name: str) -> str:
    return file_name.rsplit(".", 1)[0]
