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
.block-container { padding-top: 5.4rem; padding-bottom: 3rem; max-width: 1400px; }
footer { visibility: hidden; }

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
.rh-theme-toggle { display:flex; align-items:center; gap:7px; cursor:pointer; user-select:none; padding:4px 2px; }
.rh-theme-toggle .rh-tt-label { font-weight:600; font-size:13px; }
.rh-tt-track { position:relative; width:34px; height:18px; border-radius:999px; background:rgba(255,255,255,.30);
  transition: background .2s; }
.rh-tt-knob { position:absolute; top:2px; left:2px; width:14px; height:14px; border-radius:50%%; background:#FFFFFF;
  transition: left .2s; box-shadow:0 1px 3px rgba(0,0,0,.3); }
.rh-theme-toggle[aria-checked="true"] .rh-tt-track { background:#38BDF8; }
.rh-theme-toggle[aria-checked="true"] .rh-tt-knob { left:18px; }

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
.cap-bar { display:flex; justify-content:flex-end; align-items:center; gap:8px; margin: 0 0 -8px 0; }
.cap-btn { display:inline-flex; align-items:center; gap:5px; font: 600 12.5px 'Segoe UI', system-ui, sans-serif; cursor:pointer;
  color:#0369A1; background:#FFFFFF; border:1px solid #7DD3FC; border-radius:999px; padding:4px 12px; }
.cap-btn:hover { background:#E0F2FE; border-color:#0284C7; }
.cap-btn:disabled { opacity:.6; cursor:wait; }
.cap-msg { font-size:12px; color: var(--muted); }
.cap-inner { display:inline-block; min-width:100%%; }
[data-testid="stPlotlyChart"] { background:#FFFFFF; border-radius: 14px; overflow: hidden; border: 1px solid var(--line);
  box-shadow: 0 3px 12px var(--shadow); padding: 4px 6px; }
[data-testid="stPlotlyChart"] .modebar { opacity: 1 !important; }
[data-testid="stPlotlyChart"] .modebar-btn[data-title*="png" i] path { fill: #0284C7 !important; }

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


def inject_css(mode: str | None = None) -> None:
    """CSS chung cho cả 2 theme. Màu theo theme dùng biến CSS --rh-*; theme đang hiển thị do
    trình duyệt quyết định (thuộc tính <html data-rh-theme>, xem core/theme.py)."""
    v = {k: f"var(--rh-{k.replace('_', '-')})" for k in THEME_VARS["light"]}
    v["metric_rules"] = "\n".join(
        f'[data-testid="stColumn"]:nth-child({i + 1}) [data-testid="stMetric"] {{ --accent: {c}; }}'
        for i, c in enumerate(METRIC_ACCENTS))

    def decl(mode_):
        return "".join(f"--rh-{k.replace('_', '-')}: {val};" for k, val in THEME_VARS[mode_].items())

    theme_vars = (f"<style>:root, html[data-rh-theme='light'] {{{decl('light')}}}\n"
                  f"html[data-rh-theme='dark'] {{{decl('dark')}}}\n"
                  "html.rh-switching [data-testid='stMainMenuPopover'] {{ opacity:0 !important; }}\n"
                  "[data-testid='stMainMenu'] {{ visibility:hidden !important; width:0 !important; }}\n"
                  "</style>").replace("{{", "{").replace("}}", "}")
    st.html(theme_vars + (GLOBAL_CSS % v))


def page_header(title: str, subtitle: str = "", eyebrow: str = "", icon: str | None = None) -> None:
    badge = (f"<div class='hero-icon'>{ms(icon, 30, '#FFFFFF')}</div>") if icon else ""
    st.html(f"""<div class="page-hero">{badge}<div><div class="eyebrow">{eyebrow}</div>
        <h1>{title}</h1><p>{subtitle}</p></div></div>""")


def block_title(text: str) -> None:
    st.markdown(f"<div class='block-title'>{text}</div>", unsafe_allow_html=True)


_CAPTURE_JS = r"""
<script>
(function () {
  if (window.__rhCapture) return;            // chỉ gắn 1 lần cho cả trang
  window.__rhCapture = true;
  function loadLib() {
    if (window.html2canvas) return Promise.resolve();
    return new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = 'app/static/html2canvas.min.js';   // thư viện đi kèm app, không cần internet
      s.onload = ok; s.onerror = function () { fail(new Error('Không tải được html2canvas')); };
      document.head.appendChild(s);
    });
  }
  function render(id) {
    var el = document.getElementById(id);
    return loadLib().then(function () {
      return window.html2canvas(el, {
        backgroundColor: '#ffffff', scale: 2, logging: false, useCORS: true,
        width: el.scrollWidth, windowWidth: Math.max(document.documentElement.clientWidth, el.scrollWidth + 80),
        onclone: function (doc) {
          var c = doc.getElementById(id);
          c.style.background = '#ffffff'; c.style.padding = '14px';
          var box = doc.getElementById(id + '-box');
          if (box) { box.style.overflow = 'visible'; box.style.background = '#ffffff'; }
          // html2canvas vẽ lệch chữ số khi dùng tabular-nums -> tắt riêng trên bản sao để chụp
          c.querySelectorAll('*').forEach(function (n) { n.style.fontVariantNumeric = 'normal'; });
        }
      });
    });
  }
  function flash(btn, txt) {
    var m = btn.parentNode.querySelector('.cap-msg'); if (!m) return;
    m.textContent = txt; setTimeout(function () { m.textContent = ''; }, 2500);
  }
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('.cap-btn');
    if (!btn) return;
    var id = btn.getAttribute('data-target'), name = btn.getAttribute('data-name'), mode = btn.getAttribute('data-mode');
    btn.disabled = true; flash(btn, 'Đang chụp...');
    render(id).then(function (canvas) {
      canvas.toBlob(function (blob) {
        if (mode === 'copy') {
          navigator.clipboard.write([new ClipboardItem({'image/png': blob})])
            .then(function () { flash(btn, 'Đã sao chép ảnh — dán (Ctrl+V) vào email/báo cáo'); })
            .catch(function () { flash(btn, 'Trình duyệt không cho sao chép, hãy dùng nút Tải ảnh'); });
        } else {
          var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name + '.png';
          document.body.appendChild(a); a.click(); a.remove(); flash(btn, 'Đã tải ảnh');
        }
        btn.disabled = false;
      }, 'image/png');
    }).catch(function (err) { btn.disabled = false; flash(btn, 'Lỗi: ' + err.message); });
  });
  // Nút "Sao chép" chỉ dùng được khi trang chạy https hoặc localhost
  if (!(window.isSecureContext && navigator.clipboard && window.ClipboardItem)) {
    var st = document.createElement('style'); st.textContent = '.cap-btn[data-mode=copy]{display:none}';
    document.head.appendChild(st);
  }
})();
</script>
"""


def show_html(html: str, capture: bool = True, name: str | None = None) -> None:
    """Hiển thị bảng báo cáo HTML trong khung nền sáng.

    capture=True: thêm nút chụp ảnh bảng (tải PNG nét gấp đôi, nền trắng; có nút Sao chép khi chạy https/localhost).
    Tên file lấy từ `name`, hoặc tự lấy từ tiêu đề (caption) của bảng.
    Bảng (chứa dữ liệu upload) KHÔNG chạy JavaScript; chỉ thanh nút (nội dung cố định) mới có script.
    """
    import datetime as _dt
    import re as _re
    import uuid as _uuid
    if not capture:
        st.html(f"<div class='report-scroll'>{html}</div>")
        return
    if not name:
        m = _re.search(r"<caption[^>]*>(.*?)</caption>", html, _re.S)
        name = _re.sub(r"<[^>]+>", " ", m.group(1)) if m else "bang_bao_cao"
    uid = "cap" + _uuid.uuid4().hex[:10]
    fname = f"{_slug(name)}_{_dt.date.today():%Y-%m-%d}"
    cam, copy = ms("photo_camera", 17), ms("content_copy", 16)
    st.html(f"""<div class='cap-bar'><span class='cap-msg'></span>
        <button class='cap-btn' data-mode='copy' data-target='{uid}' data-name='{fname}' title='Sao chép ảnh bảng vào clipboard'>{copy} Sao chép</button>
        <button class='cap-btn' data-target='{uid}' data-name='{fname}' title='Tải ảnh PNG của bảng'>{cam} Chụp ảnh bảng</button>
        </div>{_CAPTURE_JS}""", unsafe_allow_javascript=True)
    st.html(f"<div class='report-scroll' id='{uid}-box'><div class='cap-inner' id='{uid}'>{html}</div></div>")


def download(label: str, data: bytes, file_name: str, key: str | None = None, primary: bool = False,
             drive: str | None = None, period=None) -> None:
    """Nút tải Excel. drive='Tên báo cáo' -> thêm nút 'Lưu lên Google Drive' (nếu đã cấu hình)."""
    st.download_button(label, data=data, file_name=file_name, key=key or file_name, icon=":material/download:",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       type="primary" if primary else "secondary", width="stretch")
    if drive:
        from core.gdrive import drive_button
        drive_button(data, file_name, drive, period, key=f"drive_{key or file_name}")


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
    """Khung biểu đồ Plotly thống nhất. Luôn nền trắng, chữ tối (ở cả 2 theme) để ảnh tải về
    dán vào báo cáo luôn rõ ràng."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="#FFFFFF",
                      paper_bgcolor="#FFFFFF", font=dict(family="Segoe UI, Arial", size=12, color="#334155"),
                      title_font=dict(size=14, color="#0C4A6E"), legend_title_text="", colorway=CHART_COLORS)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E3EEF7")
    return fig


def _slug(text: str) -> str:
    """'Phễu chung – % so với bước trước' -> 'Pheu_chung_so_voi_buoc_truoc' (tên file không dấu)."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", str(text).replace("đ", "d").replace("Đ", "D"))
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")
    return t[:60] or "bieu_do"


CHART_CONFIG = {
    "displayModeBar": True,      # luôn hiện thanh công cụ (có nút máy ảnh)
    "displaylogo": False,
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines",
                               "hoverClosestCartesian", "hoverCompareCartesian"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}


def show_chart(fig, container=None, filename: str | None = None) -> None:
    """Hiển thị biểu đồ Plotly kèm nút chụp ảnh (biểu tượng máy ảnh -> tải PNG nét gấp đôi).

    Tên file ảnh lấy theo tiêu đề biểu đồ + ngày, vd: Pheu_chung_so_voi_buoc_truoc_2026-11-28.png
    """
    import datetime as _dt
    title = filename or (fig.layout.title.text if fig.layout.title and fig.layout.title.text else "bieu_do")
    cfg = dict(CHART_CONFIG)
    cfg["toImageButtonOptions"] = {**CHART_CONFIG["toImageButtonOptions"],
                                   "filename": f"{_slug(title)}_{_dt.date.today():%Y-%m-%d}"}
    (container or st).plotly_chart(fig, theme=None, width="stretch", config=cfg)


def stem(file_name: str) -> str:
    return file_name.rsplit(".", 1)[0]
