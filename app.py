"""Điểm chạy chính:  streamlit run app.py

Menu ngang phía trên, mỗi nhóm là một dropdown. Thêm báo cáo mới: tạo file trong views/
rồi thêm một dòng st.Page(...) vào nhóm phù hợp bên dưới.
"""
import warnings
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"
APP_VERSION = "2026.12.06c"
st.session_state["_app_version"] = APP_VERSION

warnings.filterwarnings("ignore", category=FutureWarning)  # pandas FutureWarning (notebook gốc cũng có)

from core.theme import theme_toggle
from core.ui import inject_css

st.set_page_config(page_title="Reporting Hub", page_icon=str(ASSETS / "icon.svg"), layout="wide")

# Giữ giá trị các ô tham số (key bắt đầu bằng "p_") khi chuyển trang
for k in [k for k in st.session_state.keys() if str(k).startswith("p_")]:
    st.session_state[k] = st.session_state[k]

inject_css()
theme_toggle()
st.logo(str(ASSETS / "logo.svg"), size="large")

pages = {
    ":material/space_dashboard: Dashboard": [
        st.Page("views/home.py", title="Tổng quan", icon=":material/space_dashboard:", default=True),
        st.Page("views/sales_funnel.py", title="Sales Funnel Dashboard", icon=":material/filter_alt:", url_path="sales-funnel"),
    ],
    ":material/trending_up: Sales": [
        st.Page("views/sales_daily.py", title="Daily Sales Report", icon=":material/today:", url_path="sales-daily"),
        st.Page("views/sales_monthly.py", title="Monthly Sales Report", icon=":material/calendar_month:", url_path="sales-monthly"),
    ],
    ":material/handshake: Nego": [
        st.Page("views/nego_kpi.py", title="KPI Negotiator", icon=":material/target:", url_path="nego-kpi"),
        st.Page("views/nego_chia_profile.py", title="Chia Profile", icon=":material/groups:", url_path="nego-chia-profile"),
    ],
    ":material/policy: Audit SIF": [
        st.Page("views/audit_sif.py", title="Audit SIF Report", icon=":material/fact_check:", url_path="audit-sif"),
    ],
    ":material/rule: Check data": [
        st.Page("views/check_sif.py", title="Check upload SIF", icon=":material/cloud_done:", url_path="check-sif"),
        st.Page("views/check_dup_task.py", title="Check dup task", icon=":material/difference:", url_path="check-dup-task"),
        # st.Page("views/map_scrub.py", title="Map scrub account", icon=":material/join_inner:", url_path="map-scrub"),
        st.Page("views/unmapped_check.py", title="Check unmapped scrub account", icon=":material/manage_search:",
                url_path="check-unmapped"),
    ],
}

nav = st.navigation(pages, position="top")
nav.run()
