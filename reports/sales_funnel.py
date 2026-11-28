"""Sales Funnel Dashboard — chép từ Sales_Funnel_Dashboard.ipynb (ô "Hàm dựng dashboard").

Khác notebook đúng 2 điểm, kết quả giữ nguyên:
  - Styler.background_gradient -> reports.colormap.background_gradient (không cần matplotlib, cùng màu).
  - Bỏ show_fig() (chỉ dùng cho Jupyter); trên web, biểu đồ hiển thị bằng st.plotly_chart.
"""
from reports.colormap import background_gradient

# ==========================================================
# Phần lõi dashboard: KPI, bảng định dạng, biểu đồ
#   Phần 1 – Hiệu quả chung:  Total lead → Has report → Enrolled → WC
#   Phần 2 – Hiệu quả Billable: % Billable, so sánh Billable / Non-billable, theo Vendor
# ==========================================================
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ---------- Màu & chữ ----------
INK = "#1f2328"
INK_2 = "#57606a"
GRID = "#eaeef2"
SURFACE = "#ffffff"
FONT = "Inter, 'Segoe UI', Roboto, Arial, sans-serif"

# Các bước của phễu chung (đếm lũy tiến)
STAGES = ["Total_lead", "Has_report", "Enrolled", "WC"]
LABELS = {"Total_lead": "Total lead", "Has_report": "Has report", "Enrolled": "Enrolled", "WC": "WC",
          "Billable": "Billable", "Non_billable": "Non-billable"}
COLORS = {"Total_lead": "#4f46e5", "Has_report": "#059669", "Enrolled": "#d97706", "WC": "#e11d48",
          "Billable": "#0284c7", "Non_billable": "#64748b"}
GRAD = {"Total_lead": ("#3730a3", "#6366f1"), "Has_report": ("#065f46", "#10b981"),
        "Enrolled": ("#92400e", "#f59e0b"), "WC": ("#9f1239", "#f43f5e"),
        "Billable": ("#075985", "#0ea5e9"), "Non_billable": ("#334155", "#64748b")}
CMAPS = {"Total_lead": "Purples", "Has_report": "Greens", "Enrolled": "Oranges", "WC": "RdPu",
         "Billable": "Blues", "Non_billable": "Greys"}
DASH = {"Has_report": "solid", "Enrolled": "dash", "WC": "dot", "Billable": "solid"}
SYMBOL = {"Has_report": "circle", "Enrolled": "square", "WC": "diamond", "Billable": "circle"}
PREV = {"Has_report": "Total_lead", "Enrolled": "Has_report", "WC": "Enrolled"}

# Cột tỷ lệ (pivot2): trên tổng lead và chuyển đổi từng bước
RATE_MAP = {"% Has report": "Has_report", "% Enrolled": "Enrolled", "% WC": "WC"}
STEP_MAP = {"Lead → Report": "Has_report", "Report → Enrolled": "Enrolled", "Enrolled → WC": "WC"}
ALL_RATE_MAP = {**RATE_MAP, **STEP_MAP}


# ==========================================================
# Chuẩn bị dữ liệu
# ==========================================================
REQUIRED_COLS = ["ID", "Created Date", "Billing Status", "Has Report", "WC Status", "Enrolled Date",
                 "Vendor", "Frontend Company", "Assignee"]


def prepare_data(raw):
    """Giữ đúng các cột cần cho báo cáo (bỏ thông tin cá nhân khác) và chuẩn hóa chuỗi/ngày.
    Báo lỗi rõ ràng nếu file thiếu cột."""
    missing = [c for c in REQUIRED_COLS if c not in raw.columns]
    if missing:
        raise ValueError("File thiếu cột: " + ", ".join(missing))
    df = raw[REQUIRED_COLS].copy()
    df["Created Date"] = pd.to_datetime(df["Created Date"], errors="coerce")
    df["Enrolled Date"] = pd.to_datetime(df["Enrolled Date"], errors="coerce")
    df = df[df["Created Date"].notna()]
    for c in ["Billing Status", "Has Report", "WC Status"]:
        df[c + "_clean"] = df[c].astype(str).str.strip().str.upper()
    for c in ["Vendor", "Frontend Company", "Assignee"]:
        df[c] = df[c].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    df["Created_Month"] = df["Created Date"].dt.to_period("M").astype(str)
    return df


# ==========================================================
# Tính toán
# ==========================================================
def add_flags(data):
    """Gắn cờ 0/1 cho từng lead. Phễu đếm LŨY TIẾN:
       Has report = Has Report là YES/TRUE
       Enrolled   = Has report VÀ có Enrolled Date
       WC         = Enrolled   VÀ WC Status = COMPLETED
    Billable là thuộc tính riêng (Billing Status = BILLABLE), dùng ở Phần 2."""
    f = pd.DataFrame(index=data.index)
    f["Month"] = data["Created Date"].dt.to_period("M").astype(str)
    f["Vendor"] = data["Vendor"].fillna("Unknown").astype(str)
    f["Total_lead"] = 1
    rep = data["Has Report_clean"].isin(["TRUE", "YES"])
    enr_raw = data["Enrolled Date"].notna()
    wc_raw = data["WC Status_clean"].eq("COMPLETED")
    f["Has_report"] = rep.astype(int)
    f["Enrolled"] = (rep & enr_raw).astype(int)
    f["WC"] = (rep & enr_raw & wc_raw).astype(int)
    f["Billable"] = data["Billing Status_clean"].eq("BILLABLE").astype(int)
    # Lead đi tắt (không theo đúng trình tự) – để cảnh báo, không đưa vào phễu
    f["skip_enroll"] = (enr_raw & ~rep).astype(int)
    f["skip_wc"] = (wc_raw & ~(rep & enr_raw)).astype(int)
    return f


def funnel_counts(f, by):
    return f.groupby(by)[STAGES].sum()


def rates(c):
    """Tỷ lệ trên tổng lead + chuyển đổi từng bước, từ bảng số lượng."""
    r = pd.DataFrame(index=c.index)
    for col, st in RATE_MAP.items():
        r[col] = (c[st] / c["Total_lead"]).where(c["Total_lead"] > 0, 0)
    for col, st in STEP_MAP.items():
        prev = c[PREV[st]]
        r[col] = (c[st] / prev).where(prev > 0, 0)
    return r


def with_total(c):
    tot = c.sum().to_frame("Tổng").T
    return pd.concat([c, tot])


def billable_month_table(f):
    """Phần 2 theo tháng: chất lượng lead (% Billable) và chuyển đổi trong nhóm Billable."""
    g = f.groupby("Month")
    b = f[f["Billable"] == 1].groupby("Month")[STAGES].sum().reindex(g.size().index, fill_value=0)
    t = pd.DataFrame({"Total lead": g["Total_lead"].sum(), "Billable": b["Total_lead"],
                      "B · Has report": b["Has_report"], "B · Enrolled": b["Enrolled"], "B · WC": b["WC"]})
    t = with_total(t)
    t["% Billable"] = (t["Billable"] / t["Total lead"]).where(t["Total lead"] > 0, 0)
    t["% Enrolled / Billable"] = (t["B · Enrolled"] / t["Billable"]).where(t["Billable"] > 0, 0)
    return t


def vendor_table(f):
    """Phần 2 theo Vendor: số lead, % Billable, chuyển đổi trong nhóm Billable."""
    g = f.groupby("Vendor")
    b = f[f["Billable"] == 1].groupby("Vendor")[STAGES].sum().reindex(g.size().index, fill_value=0)
    t = pd.DataFrame({"Total lead": g["Total_lead"].sum(), "Billable": b["Total_lead"],
                      "B · Enrolled": b["Enrolled"], "Enrolled (tất cả)": g["Enrolled"].sum()})
    t = t.sort_values("Total lead", ascending=False)
    t = with_total(t)
    t["% Billable"] = (t["Billable"] / t["Total lead"]).where(t["Total lead"] > 0, 0)
    t["% Enrolled / Billable"] = (t["B · Enrolled"] / t["Billable"]).where(t["Billable"] > 0, 0)
    t["% Enrolled (tất cả)"] = (t["Enrolled (tất cả)"] / t["Total lead"]).where(t["Total lead"] > 0, 0)
    t = t[["Total lead", "Billable", "% Billable", "B · Enrolled", "% Enrolled / Billable",
           "Enrolled (tất cả)", "% Enrolled (tất cả)"]]
    return t


# Giữ tương thích tên cũ: pivot1 (số lượng) và pivot2 (tỷ lệ) của phễu chung theo tháng
def build_pivots(data):
    f = add_flags(data)
    p1 = funnel_counts(f, "Month")
    p1.index.name = "Created Month"
    return p1, rates(p1)


# ==========================================================
# KPI cards
# ==========================================================
def _card(key, label, value, pill="", pill_txt="", line2="&nbsp;"):
    a, b = GRAD[key]
    sub = f"<span class='pill'>{pill}</span><span>{pill_txt}</span>" if pill else f"<span>{pill_txt}</span>"
    return f"""
    <div class="kpi" style="background:linear-gradient(135deg,{a} 0%,{b} 100%)">
      <div class="kpi-label">{label}</div>
      <div class="kpi-value">{value}</div>
      <div class="kpi-sub">{sub}</div>
      <div class="kpi-sub2">{line2}</div>
    </div>"""


def _pct(a, b):
    return f"{a/b:.1%}" if b else "–"


def kpi_overall(f):
    t = f[STAGES].sum()
    total = int(t["Total_lead"])
    cards = [_card("Total_lead", "Total lead", f"{total:,}", pill_txt="Tổng lead trong kỳ")]
    for st in STAGES[1:]:
        v = int(t[st])
        cards.append(_card(st, LABELS[st], f"{v:,}", _pct(v, int(t[PREV[st]])),
                           f"so với {LABELS[PREV[st]]}", f"{_pct(v, total)} trên tổng lead"))
    return f"<div class='kpi-row k4'>{''.join(cards)}</div>"


def kpi_billable(f):
    total = len(f)
    b = f[f["Billable"] == 1]
    nb = f[f["Billable"] == 0]
    nbill, be = len(b), int(b["Enrolled"].sum())
    nbe = int(nb["Enrolled"].sum())
    cards = [
        _card("Billable", "Billable", f"{nbill:,}", _pct(nbill, total), "trên tổng lead",
              f"{total - nbill:,} lead non-billable"),
        _card("Billable", "Billable → Enrolled", _pct(be, nbill), pill_txt=f"{be:,} / {nbill:,} lead billable",
              line2=f"Has report: {_pct(int(b['Has_report'].sum()), nbill)}"),
        _card("Non_billable", "Non-billable → Enrolled", _pct(nbe, len(nb)),
              pill_txt=f"{nbe:,} / {len(nb):,} lead non-billable",
              line2=f"Has report: {_pct(int(nb['Has_report'].sum()), len(nb))}"),
        _card("Enrolled", "Enrolled từ lead billable", _pct(be, be + nbe),
              pill_txt=f"{be:,} / {be + nbe:,} enrolled", line2="tỷ trọng trong tổng enrolled"),
    ]
    return f"<div class='kpi-row k4'>{''.join(cards)}</div>"


def skip_note(f):
    se, sw = int(f["skip_enroll"].sum()), int(f["skip_wc"].sum())
    if not (se or sw):
        return ""
    parts = []
    if se:
        parts.append(f"{se:,} lead có Enrolled Date nhưng không có report")
    if sw:
        parts.append(f"{sw:,} lead WC = COMPLETED nhưng chưa enroll/không có report")
    return ("<div class='info'><b>Không tính vào phễu:</b> " + "; ".join(parts) +
            ". Phễu chỉ đếm lead đi đúng trình tự Has report → Enrolled → WC.</div>")


# ==========================================================
# Bảng định dạng
# ==========================================================
TABLE_CSS = [
    {"selector": "", "props": [("border-collapse", "collapse"), ("font-family", FONT),
                               ("font-size", "13px"), ("color", INK), ("width", "100%")]},
    {"selector": "thead th", "props": [("background", "#f6f8fa"), ("color", INK_2), ("font-weight", "600"),
                                       ("text-align", "right"), ("padding", "8px 12px"),
                                       ("border-bottom", "2px solid #d0d7de"), ("white-space", "nowrap")]},
    {"selector": "thead th.blank, thead th.index_name", "props": [("text-align", "left")]},
    {"selector": "tbody th", "props": [("text-align", "left"), ("font-weight", "500"), ("padding", "7px 12px"),
                                       ("border-bottom", "1px solid #eaeef2"), ("white-space", "nowrap")]},
    {"selector": "tbody td", "props": [("text-align", "right"), ("padding", "7px 12px"),
                                       ("border-bottom", "1px solid #eaeef2"),
                                       ("font-variant-numeric", "tabular-nums")]},
    {"selector": "tbody tr:hover td, tbody tr:hover th", "props": [("background-color", "#f6f8fa")]},
    {"selector": "tbody tr:last-child td, tbody tr:last-child th",
     "props": [("font-weight", "700"), ("border-top", "2px solid #d0d7de"), ("background", "#f6f8fa")]},
    {"selector": "caption", "props": [("caption-side", "top"), ("text-align", "left"), ("font-size", "14px"),
                                      ("font-weight", "600"), ("color", INK), ("padding", "0 0 8px 0")]},
]


def _head_colors(keys, sep_before=()):
    css = []
    for i, k in enumerate(keys):
        props = [("border-bottom", f"3px solid {COLORS[k]}"), ("color", COLORS[k])]
        css.append({"selector": f"thead th.col{i}", "props": props})
    for i in sep_before:
        css.append({"selector": f"thead th.col{i}, td.col{i}", "props": [("border-left", "2px solid #d0d7de")]})
    return css


def style_pivot1(p1t):
    body = p1t.index[:-1]
    sty = p1t.rename(columns=LABELS).style.format("{:,.0f}")
    for st in STAGES:
        sty = sty.bar(subset=pd.IndexSlice[body, [LABELS[st]]], color=GRAD[st][1] + "40", vmin=0)
    return (sty.set_table_styles(TABLE_CSS + _head_colors(STAGES))
               .set_caption("Số lượng theo tháng (pivot1)"))


def style_pivot2(p2t):
    body = p2t.index[:-1]
    sty = p2t.style.format("{:.1%}")
    for c, st in ALL_RATE_MAP.items():
        sty = background_gradient(sty, CMAPS[st], subset=pd.IndexSlice[body, [c]],
                                      vmin=0, vmax=1, low=0.05, high=0.25)
    return (sty.set_table_styles(TABLE_CSS + _head_colors(list(ALL_RATE_MAP.values()), sep_before=[3]))
               .set_caption("Tỷ lệ (pivot2): 3 cột đầu trên tổng lead · 3 cột sau là chuyển đổi từng bước"))


def style_billable_month(t):
    body = t.index[:-1]
    keys = ["Total_lead", "Billable", "Has_report", "Enrolled", "WC", "Billable", "Enrolled"]
    sty = t.style.format("{:,.0f}").format("{:.1%}", subset=["% Billable", "% Enrolled / Billable"])
    sty = sty.bar(subset=pd.IndexSlice[body, ["Billable"]], color=GRAD["Billable"][1] + "40", vmin=0)
    for c, k in [("% Billable", "Billable"), ("% Enrolled / Billable", "Enrolled")]:
        sty = background_gradient(sty, CMAPS[k], subset=pd.IndexSlice[body, [c]],
                                      vmin=0, vmax=1, low=0.05, high=0.25)
    return (sty.set_table_styles(TABLE_CSS + _head_colors(keys, sep_before=[5]))
               .set_caption("Billable theo tháng – cột “B ·” chỉ đếm lead billable"))


def style_vendor(t):
    body = t.index[:-1]
    keys = ["Total_lead", "Billable", "Billable", "Enrolled", "Enrolled", "Non_billable", "Non_billable"]
    pct = ["% Billable", "% Enrolled / Billable", "% Enrolled (tất cả)"]
    sty = t.style.format("{:,.0f}").format("{:.1%}", subset=pct)
    sty = sty.bar(subset=pd.IndexSlice[body, ["Total lead"]], color=GRAD["Total_lead"][1] + "33", vmin=0)
    for c, k in [("% Billable", "Billable"), ("% Enrolled / Billable", "Enrolled"),
                 ("% Enrolled (tất cả)", "Non_billable")]:
        sty = background_gradient(sty, CMAPS[k], subset=pd.IndexSlice[body, [c]],
                                      vmin=0, vmax=1, low=0.05, high=0.25)
    return (sty.set_table_styles(TABLE_CSS + _head_colors(keys, sep_before=[5]))
               .set_caption("Hiệu quả theo Vendor (sắp xếp theo số lead)"))


# ==========================================================
# Biểu đồ
# ==========================================================
def _base_layout(fig, title, height=380):
    fig.update_layout(
        template="plotly_white",
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=INK, family=FONT)),
        font=dict(family=FONT, size=12, color=INK_2),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, height=height,
        margin=dict(l=10, r=20, t=70, b=10),
        legend=dict(orientation="h", y=1.1, x=0, xanchor="left", font=dict(color=INK)),
        hoverlabel=dict(bgcolor="white", font=dict(family=FONT, color=INK), bordercolor="#d0d7de"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#d0d7de", tickfont=dict(color=INK_2), type="category")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=INK_2))
    return fig


def _funnel_trace(vals, colors, labels):
    return go.Funnel(
        y=labels, x=vals,
        marker=dict(color=colors, line=dict(color="white", width=2)),
        textinfo="value+percent previous", textfont=dict(family=FONT, size=13),
        connector=dict(fillcolor="#f3f5f7", line=dict(width=0)),
        hovertemplate=("<b>%{y}</b><br>%{x:,} lead<br>%{percentPrevious:.1%} so với bước trước"
                       "<br>%{percentInitial:.1%} so với bước đầu<extra></extra>"))


def chart_funnel(f):
    t = f[STAGES].sum()
    fig = go.Figure(_funnel_trace([int(t[s]) for s in STAGES], [COLORS[s] for s in STAGES],
                                  [LABELS[s] for s in STAGES]))
    _base_layout(fig, "Phễu chung – % so với bước trước", height=330)
    fig.update_yaxes(tickfont=dict(color=INK, size=13), gridcolor="rgba(0,0,0,0)")
    fig.update_xaxes(type="linear", visible=False)  # trục giá trị phải là số, nếu không phễu bị ngược
    fig.update_layout(margin=dict(l=10, r=20, t=50, b=10))
    return fig


def chart_funnel_compare(f):
    """Hai phễu cạnh nhau: Billable và Non-billable, mỗi phễu tính trên chính nhóm của nó."""
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.04,
                        subplot_titles=["Billable", "Non-billable"])
    labels = ["Lead", "Has report", "Enrolled", "WC"]
    for i, (flag, key) in enumerate([(1, "Billable"), (0, "Non_billable")], start=1):
        t = f[f["Billable"] == flag][STAGES].sum()
        cols = [COLORS[key], COLORS["Has_report"], COLORS["Enrolled"], COLORS["WC"]]
        fig.add_trace(_funnel_trace([int(t[s]) for s in STAGES], cols, labels), row=1, col=i)
    _base_layout(fig, "Billable và Non-billable – phễu của từng nhóm", height=340)
    fig.update_xaxes(type="linear", visible=False)
    fig.update_yaxes(tickfont=dict(color=INK, size=13), gridcolor="rgba(0,0,0,0)")
    fig.update_layout(showlegend=False, margin=dict(l=10, r=20, t=80, b=10))
    for a in fig.layout.annotations:
        a.font = dict(size=13, color=INK, family=FONT)
    return fig


def chart_group_rates(f):
    """% Has report / Enrolled / WC trên số lead của mỗi nhóm – so sánh trực tiếp."""
    fig = go.Figure()
    for flag, key in [(1, "Billable"), (0, "Non_billable")]:
        g = f[f["Billable"] == flag]
        n = len(g)
        vals = [g[s].sum() / n if n else 0 for s in STAGES[1:]]
        fig.add_bar(name=LABELS[key], x=[LABELS[s] for s in STAGES[1:]], y=vals, marker_color=COLORS[key],
                    text=[f"{v:.1%}" for v in vals], textposition="outside", textfont=dict(color=INK),
                    hovertemplate=f"<b>{LABELS[key]}</b> · %{{x}}<br>%{{y:.1%}} trên lead của nhóm<extra></extra>")
    _base_layout(fig, "Tỷ lệ trên số lead của từng nhóm", height=340)
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    fig.update_yaxes(tickformat=".0%", rangemode="tozero")
    return fig


def chart_counts(p1):
    fig = go.Figure()
    for s in STAGES:
        fig.add_bar(name=LABELS[s], x=p1.index, y=p1[s], marker_color=COLORS[s],
                    marker_line=dict(color="white", width=1),
                    hovertemplate=f"<b>{LABELS[s]}</b> · %{{x}}<br>%{{y:,}} lead<extra></extra>")
    _base_layout(fig, "Số lượng theo tháng")
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.06)
    fig.update_yaxes(rangemode="tozero")
    return fig


def chart_rate_lines(df, cols, keys, title):
    """Đường tỷ lệ theo tháng; khi chỉ có 1 tháng thì dùng cột ngang."""
    if len(df) == 1:
        row = df.iloc[0]
        fig = go.Figure(go.Bar(
            x=[row[c] for c in cols], y=cols, orientation="h", marker=dict(color=[COLORS[k] for k in keys]),
            text=[f"{row[c]:.1%}" for c in cols], textposition="outside", textfont=dict(color=INK, family=FONT),
            hovertemplate="<b>%{y}</b><br>%{x:.1%}<extra></extra>"))
        _base_layout(fig, f"{title} – {df.index[0]}", height=70 + 52 * len(cols))
        fig.update_xaxes(type="linear", tickformat=".0%", range=[0, 1.12], showgrid=True, gridcolor=GRID)
        fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(color=INK, size=13))
        return fig
    fig = go.Figure()
    for c, k in zip(cols, keys):
        fig.add_scatter(name=c, x=df.index, y=df[c], mode="lines+markers",
                        line=dict(color=COLORS[k], width=2.5, dash=DASH.get(k, "solid")),
                        marker=dict(size=10, color=COLORS[k], symbol=SYMBOL.get(k, "circle"),
                                    line=dict(color="white", width=1.5)),
                        hovertemplate=f"<b>{c}</b> · %{{x}}<br>%{{y:.1%}}<extra></extra>")
        fig.add_annotation(x=df.index[-1], y=df[c].iloc[-1], text=f"{df[c].iloc[-1]:.1%}", showarrow=False,
                           xanchor="left", xshift=8, font=dict(size=11, color=INK, family=FONT))
    _base_layout(fig, title)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat=".0%", range=[0, 1.05])
    fig.update_xaxes(showspikes=True, spikecolor="#d0d7de", spikethickness=1, spikedash="solid")
    return fig


# ==========================================================
# CSS & ghép dashboard
# ==========================================================
DASH_CSS = f"""
<style>
.dash-wrap {{ font-family:{FONT}; color:{INK}; }}
.dash-head {{ display:flex; flex-wrap:wrap; gap:6px 16px; justify-content:space-between; align-items:flex-end; margin:4px 0 14px; }}
.dash-head h2 {{ margin:0; font-size:20px; font-weight:700; color:{INK}; }}
.dash-head .meta {{ font-size:12px; color:{INK_2}; }}
.part {{ display:flex; flex-wrap:wrap; align-items:baseline; gap:6px 10px; margin:26px 0 6px; padding-bottom:6px; border-bottom:2px solid #e5e7eb; }}
.part .no {{ font-size:12px; font-weight:800; color:#fff; background:{INK}; border-radius:6px; padding:2px 8px; }}
.part h3 {{ margin:0; font-size:17px; font-weight:700; color:{INK}; }}
.part .q {{ font-size:12.5px; color:{INK_2}; }}
.kpi-row {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:12px 0 14px; }}
.kpi {{ border-radius:12px; padding:14px 16px; color:#fff; box-shadow:0 2px 6px rgba(15,23,42,.12); }}
.kpi-label {{ font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:.06em; opacity:.92; }}
.kpi-value {{ font-size:28px; font-weight:800; margin-top:4px; font-variant-numeric:tabular-nums; }}
.kpi-sub {{ font-size:12px; margin-top:4px; display:flex; align-items:center; gap:6px; min-height:20px; opacity:.95; }}
.kpi-sub .pill {{ background:rgba(255,255,255,.22); font-weight:700; border-radius:999px; padding:2px 8px; }}
.kpi-sub2 {{ font-size:11.5px; margin-top:2px; opacity:.85; }}
.info {{ font-size:12.5px; color:#334155; background:#f1f5f9; border:1px solid #cbd5e1;
         border-radius:8px; padding:8px 12px; margin:0 0 14px; }}
.note {{ font-size:12px; color:#7d4e00; background:#fff8e6; border:1px solid #f0d58a;
         border-radius:8px; padding:8px 12px; margin-bottom:14px; }}
.sec {{ font-size:12.5px; font-weight:600; color:{INK_2}; text-transform:uppercase; letter-spacing:.04em;
        margin:20px 0 6px; }}
</style>
"""


def _html(x):
    return ("html", f"<div class='dash-wrap'>{x}</div>")


def _part(no, title, q):
    return _html(f"<div class='part'><span class='no'>Phần {no}</span><h3>{title}</h3><span class='q'>{q}</span></div>")


def dashboard_parts(filtered_df, min_lead=1, filters_txt="Tất cả"):
    """Trả về danh sách các phần theo thứ tự: ('html', str) hoặc ('fig', Figure)."""
    parts = [("html", DASH_CSS)]
    f_all = add_flags(filtered_df)
    if f_all.empty:
        return parts + [_html("<div class='note'>Không có dữ liệu phù hợp với bộ lọc.</div>")]

    # Ẩn các tháng quá ít lead
    size = f_all.groupby("Month").size()
    small = size[size < min_lead]
    f = f_all[~f_all["Month"].isin(small.index)]
    months = sorted(f["Month"].unique())

    head = (f"<div class='dash-head'><h2>Sales Funnel Dashboard</h2><div class='meta'>{len(f):,} lead · "
            f"{(months[0] + ' → ' + months[-1]) if months else '–'} · {filters_txt}</div></div>")
    if len(small):
        head += (f"<div class='note'>Đã ẩn {len(small)} tháng có dưới {min_lead} lead "
                 f"({int(small.sum())} lead: {', '.join(small.index)}). "
                 f"Kéo thanh <b>Lead tối thiểu/tháng</b> về 1 để hiện lại.</div>")
    if f.empty:
        return parts + [_html(head)]
    parts.append(_html(head))

    # ---------------- Phần 1 ----------------
    p1 = funnel_counts(f, "Month")
    p1.index.name = "Created Month"
    p2 = rates(p1)
    p1t = with_total(p1)
    p2t = pd.concat([p2, rates(p1t.tail(1))])

    parts.append(_part(1, "Hiệu quả chung", "Total lead → Has report → Enrolled → WC (tất cả lead)"))
    parts.append(_html(kpi_overall(f) + skip_note(f)))
    parts.append(("fig", chart_funnel(f)))
    parts.append(("fig", chart_counts(p1)))
    parts.append(("html", style_pivot1(p1t).to_html()))
    parts.append(_html("<div class='sec'>Tỷ lệ chuyển đổi</div>"))
    parts.append(("fig", chart_rate_lines(p2, list(STEP_MAP), list(STEP_MAP.values()), "Chuyển đổi từng bước")))
    parts.append(("html", style_pivot2(p2t).to_html()))

    # ---------------- Phần 2 ----------------
    parts.append(_part(2, "Hiệu quả Billable", "Lead billable có chuyển đổi tốt hơn lead non-billable không?"))
    parts.append(_html(kpi_billable(f)))
    parts.append(("fig", chart_funnel_compare(f)))
    parts.append(("fig", chart_group_rates(f)))
    bm = billable_month_table(f)
    if len(bm) > 2:  # nhiều tháng: thêm xu hướng
        parts.append(("fig", chart_rate_lines(bm.iloc[:-1], ["% Billable", "% Enrolled / Billable"],
                                              ["Billable", "Enrolled"], "% Billable và % Enrolled / Billable theo tháng")))
    parts.append(("html", style_billable_month(bm).to_html()))
    parts.append(_html("<div class='sec'>Theo Vendor</div>"))
    parts.append(("html", style_vendor(vendor_table(f)).to_html()))
    return parts


# ==========================================================
# Bổ sung cho web app
# ==========================================================
def funnel_warnings(f):
    """Cảnh báo dạng danh sách cho tab Cảnh báo (cùng nội dung với skip_note)."""
    from reports.warnings import WarningLog
    warn = WarningLog()
    se, sw = int(f["skip_enroll"].sum()), int(f["skip_wc"].sum())
    if se:
        warn.add(f"{se:,} lead có Enrolled Date nhưng không có report",
                 "Không tính vào phễu (phễu chỉ đếm lead đi đúng trình tự Has report → Enrolled → WC).")
    if sw:
        warn.add(f"{sw:,} lead WC = COMPLETED nhưng chưa enroll/không có report",
                 "Không tính vào phễu (phễu chỉ đếm lead đi đúng trình tự Has report → Enrolled → WC).")
    return warn
