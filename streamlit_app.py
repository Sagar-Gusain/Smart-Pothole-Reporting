"""Main entry point for the Smart Pothole Reporting Streamlit dashboard.

Run with:
    .\\.venv\\Scripts\\streamlit.exe run streamlit_app.py
"""

import streamlit as st

from ui.api_client import DEFAULT_TEST_LAT, DEFAULT_TEST_LNG, get_health

# Initialize shared session state in one place
if "gps_lat" not in st.session_state:
    st.session_state.gps_lat = DEFAULT_TEST_LAT
if "gps_lng" not in st.session_state:
    st.session_state.gps_lng = DEFAULT_TEST_LNG
if "gps_accuracy" not in st.session_state:
    st.session_state.gps_accuracy = 10.0
if "selected_report_id" not in st.session_state:
    st.session_state.selected_report_id = None
if "last_detection_result" not in st.session_state:
    st.session_state.last_detection_result = None

# Define pages using modern st.navigation + app_pages/
dashboard_page = st.Page(
    "app_pages/dashboard.py",
    title="Dashboard",
    icon=":material/dashboard:",
    help="Detection KPIs, pending approvals, recent pothole reports, and backend status.",
    default=True,
)
detection_page = st.Page(
    "app_pages/live_detection.py",
    title="Live detection",
    icon=":material/photo_camera:",
    help="Capture webcam images or upload road photos and run YOLO11n-seg over WebSocket.",
)
gps_page = st.Page(
    "app_pages/live_gps.py",
    title="Live GPS",
    icon=":material/location_on:",
    help="View pothole markers on an interactive map and update GPS coordinates.",
)
history_page = st.Page(
    "app_pages/detection_history.py",
    title="Detection history",
    icon=":material/history:",
    help="Inspect previous pothole detections, preview snapshots, delete rows, or start reports.",
)
workflow_page = st.Page(
    "app_pages/ai_workflow.py",
    title="AI workflow",
    icon=":material/account_tree:",
    help="Track LangGraph agent progress, review generated emails, and approve or reject.",
)

page = st.navigation(
    [dashboard_page, detection_page, gps_page, history_page, workflow_page],
    position="sidebar",
)

# Compact sidebar status summary
with st.sidebar:
    st.divider()
    st.caption("Backend connection")
    health, health_err = get_health()
    if health_err:
        st.badge("FastAPI offline", color="red", icon=":material/cloud_off:")
    else:
        st.badge("FastAPI online", color="green", icon=":material/cloud_done:")
        st.caption(
            f"YOLO: {'Ready' if health.get('yolo_model_found') else 'Missing'}  \n"
            f"OpenCage MCP: {'Online' if health.get('opencage_mcp_online') else 'Offline'}  \n"
            f"Gmail OAuth: {'Ready' if health.get('gmail_oauth_ready') else 'Missing'}"
        )
    st.caption(
        f"Active GPS: `{st.session_state.gps_lat:.5f}, {st.session_state.gps_lng:.5f}`"
    )

st.title(page.title, icon=page.icon)
page.run()
