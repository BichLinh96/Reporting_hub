"""Icon Material Symbols Rounded (font có sẵn trong Streamlit, không cần mạng).

Tra tên icon: https://fonts.google.com/icons  (chọn kiểu "Rounded").
- Trong widget Streamlit (menu, tab, nút, metric...): dùng chuỗi ":material/ten_icon:".
- Trong HTML tự viết: dùng ms("ten_icon") hoặc icon_badge("ten_icon", màu).
"""

_MS = ("font-family:'Material Symbols Rounded';font-weight:normal;font-style:normal;line-height:1;letter-spacing:normal;"
       "text-transform:none;display:inline-block;white-space:nowrap;vertical-align:middle;"
       "-webkit-font-feature-settings:'liga';font-feature-settings:'liga';")


def ms(name: str, size: int = 20, color: str | None = None, fill: int = 1, weight: int = 500) -> str:
    """Icon dạng chữ trong HTML."""
    c = f"color:{color};" if color else ""
    return (f"<span style=\"{_MS}font-size:{size}px;{c}font-variation-settings:'FILL' {fill},'wght' {weight}\">"
            f"{name}</span>")


def icon_badge(name: str, accent: str, size: int = 46, radius: int = 13) -> str:
    """Mẫu B: icon đặc trắng trên ô gradient đậm có đổ bóng."""
    return (f"<div class='icon-badge' style='width:{size}px;height:{size}px;border-radius:{radius}px;"
            f"background:linear-gradient(135deg,{accent},color-mix(in srgb,{accent} 55%,white));"
            f"box-shadow:0 6px 14px color-mix(in srgb,{accent} 35%,transparent)'>"
            f"{ms(name, int(size * 0.55), '#FFFFFF')}</div>")
