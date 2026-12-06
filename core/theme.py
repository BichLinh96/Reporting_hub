"""Chuyển theme Light / Dark — riêng cho từng người dùng.

Streamlit (>= 1.46) cho khai báo cả 2 theme trong .streamlit/config.toml ([theme.light] và [theme.dark]);
mỗi trình duyệt tự chọn theme và ghi nhớ (localStorage) — không ảnh hưởng người khác.

Nút "Dark" trên thanh menu chỉ là nút bấm phía trình duyệt: nó bấm hộ mục Light/Dark trong menu ⋮ của
Streamlit (menu này được ẩn đi). Không chạy lại trang, không mất file đã tải lên.
CSS riêng của app đọc theme hiện tại qua thuộc tính <html data-rh-theme="light|dark">.
"""
import streamlit as st

from core.icons import ms

_TOGGLE = r"""
<div class="rh-theme-toggle" role="switch" tabindex="0" aria-label="Dark mode">
  __ICON__
  <span class="rh-tt-label">Dark</span>
  <span class="rh-tt-track"><span class="rh-tt-knob"></span></span>
</div>
<script>
(function () {
  var KEY = 'stActiveTheme-/-v2';
  function appBg() {                // theme đang dùng: theo lựa chọn đã lưu của trình duyệt
    var saved = null;
    try { saved = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) {}
    if (saved === 'Dark') return 'dark';
    if (saved === 'Light') return 'light';
    return (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  }
  function sync() {
    var t = appBg();
    if (!t) return;
    if (document.documentElement.getAttribute('data-rh-theme') !== t)
      document.documentElement.setAttribute('data-rh-theme', t);
    document.querySelectorAll('.rh-theme-toggle').forEach(function (b) {
      b.setAttribute('aria-checked', t === 'dark' ? 'true' : 'false');
    });
  }
  function pick(want) {             // want: 'Light' | 'Dark'
    var menu = document.querySelector('[data-testid="stMainMenu"] button') ||
               document.querySelector('[data-testid="stMainMenu"]');
    if (!menu) return;
    document.documentElement.classList.add('rh-switching');      // ẩn popover menu khi bấm hộ
    menu.click();
    var tries = 0;
    (function wait() {
      var item = document.querySelector('[data-testid="stMainMenuItem-theme-' + want + '"]');
      if (item) {
        item.click();
        setTimeout(function () {
          if (document.querySelector('[data-testid="stMainMenuPopover"]')) menu.click();   // đóng menu
          document.documentElement.classList.remove('rh-switching');
          sync();
        }, 60);
      } else if (tries++ < 40) {
        setTimeout(wait, 25);
      } else {
        document.documentElement.classList.remove('rh-switching');
      }
    })();
  }
  window.__rhPickTheme = pick;
  if (!window.__rhThemeInit) {
    window.__rhThemeInit = true;
    // Lần đầu vào app (chưa từng chọn): mặc định Light như trước, không theo theme của máy.
    try {
      var saved = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (!saved || saved === 'System') setTimeout(function () { if (appBg() === 'dark') pick('Light'); }, 300);
    } catch (e) {}
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('.rh-theme-toggle');
      if (b) pick(appBg() === 'dark' ? 'Light' : 'Dark');
    });
    document.addEventListener('keydown', function (e) {
      var b = e.target.closest && e.target.closest('.rh-theme-toggle');
      if (b && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(appBg() === 'dark' ? 'Light' : 'Dark'); }
    });
    new MutationObserver(sync).observe(document.body, {subtree: true, attributes: true, attributeFilter: ['class', 'style']});
    setInterval(sync, 1000);
  }
  sync();
})();
</script>
"""


def theme_toggle() -> None:
    """Nút gạt Light/Dark ở góc phải thanh menu (riêng từng trình duyệt)."""
    with st.container(key="theme_toggle_box"):
        st.html(_TOGGLE.replace("__ICON__", ms("dark_mode", 17, "#FFFFFF")), unsafe_allow_javascript=True)
