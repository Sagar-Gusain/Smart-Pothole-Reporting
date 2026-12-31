"""Dashboard page: detection KPIs, recent reports, and backend service status."""

import pandas as pd
import streamlit as st

from ui.api_client import (
    build_image_url,
    format_coords,
    format_timestamp,
    get_dashboard,
    get_health,
    status_label,
)

st.caption("Live overview of detections, reports, approvals, and backend services.")


@st.fragment(run_every="5s")
def render_dashboard_live() -> None:
    dashboard, err = get_dashboard()
    health, _ = get_health()

    if err or not dashboard:
        st.error(
            err or "Could not load dashboard data.",
            title="Backend unavailable",
        )
        return

    metrics = dashboard.get("metrics", {})
    detections = dashboard.get("recent_detections", [])
    reports = dashboard.get("reports", [])

    # Banner when reports are waiting for human approval
    pending = [r for r in reports if r.get("status") == "awaiting_approval"]
    if pending:
        with st.container(border=True):
            cols = st.columns([4, 1], vertical_alignment="center")
            with cols[0]:
                st.warning(
                    f"{len(pending)} report(s) are paused at human approval. "
                    "Review the drafted email before Gmail MCP sends it.",
                    title="Approval required",
                    icon=":material/verified_user:",
                )
            with cols[1]:
                if st.button(
                    "Review now",
                    type="primary",
                    width="stretch",
                    key="dash_review_pending",
                ):
                    st.session_state.selected_report_id = pending[0]["thread_id"]
                    st.switch_page("app_pages/ai_workflow.py")

    # KPI Row
    with st.container(horizontal=True):
        st.metric(
            "Potholes detected",
            metrics.get("total_potholes_detected", 0),
            icon=":material/warning:",
            border=True,
            help="Total count of potholes across all saved detections.",
        )
        st.metric(
            "Reports generated",
            metrics.get("reports_generated", 0),
            icon=":material/description:",
            border=True,
            help="Complaints drafted by the AI mail agent.",
        )
        st.metric(
            "Pending approvals",
            metrics.get("pending_approvals", 0),
            icon=":material/pending_actions:",
            border=True,
            help="Workflows paused at LangGraph human_approval interrupt.",
        )
        st.metric(
            "Submitted reports",
            metrics.get("submitted_reports", 0),
            icon=":material/mark_email_read:",
            border=True,
            help="Reports successfully sent through Gmail MCP.",
        )

    # Middle section: Recent detections + Backend health
    left, right = st.columns([3, 2], gap="medium")

    with left.card(
        "Recent detections",
        icon=":material/photo_library:",
        caption="Latest saved pothole events",
    ):
        if not detections:
            st.info(
                "No detections recorded yet. Open Live detection to scan a road photo or webcam frame.",
                icon=":material/info:",
            )
        else:
            for item in detections[:4]:
                with st.container(border=True):
                    c_img, c_info = st.columns([1, 2.5], vertical_alignment="center")
                    img_url = build_image_url(item.get("annotated_image_url"))
                    with c_img:
                        if img_url:
                            st.image(
                                img_url,
                                alt=f"Detected pothole snapshot {item.get('id', '')}",
                                width="stretch",
                            )
                        else:
                            st.caption("No image")
                    with c_info:
                        st.markdown(
                            f"**{item.get('pothole_count', 0)} pothole(s)** · "
                            f"{item.get('max_confidence', 0) * 100:.1f}% confidence"
                        )
                        st.caption(
                            f"{format_coords(item.get('latitude'), item.get('longitude'))}  \n"
                            f"{format_timestamp(item.get('timestamp'))}"
                        )
                        st.badge(status_label(item.get("status")))

    with right.card(
        "System health",
        icon=":material/monitor_heart:",
        caption="Connected Python services",
    ):
        if health:
            services = [
                ("YOLO11n-seg weights", health.get("yolo_model_found")),
                ("OpenCage MCP (:8000)", health.get("opencage_mcp_online")),
                ("Groq API key", health.get("groq_key_configured")),
                ("Tavily API key", health.get("tavily_key_configured")),
                ("Gmail OAuth token", health.get("gmail_oauth_ready")),
            ]
            health_df = pd.DataFrame(
                [
                    {
                        "Service": name,
                        "Status": "Ready" if ok else "Offline / missing",
                    }
                    for name, ok in services
                ]
            )
            st.dataframe(
                health_df,
                hide_index=True,
                width="stretch",
                alt="Backend service availability status",
            )
        else:
            st.caption("Waiting for health response...")

        st.divider()
        st.caption("Quick actions")
        if st.button(
            "Open live detection",
            icon=":material/photo_camera:",
            type="primary",
            width="stretch",
            key="dash_go_detect",
        ):
            st.switch_page("app_pages/live_detection.py")
        if st.button(
            "Open AI workflow",
            icon=":material/account_tree:",
            width="stretch",
            key="dash_go_workflow",
        ):
            st.switch_page("app_pages/ai_workflow.py")

    # Recent system activity (workflow runs)
    with st.card(
        "Recent workflow runs",
        icon=":material/timeline:",
        caption="Latest LangGraph executions and outcomes",
    ):
        if not reports:
            st.info("No workflow runs started yet.", icon=":material/info:")
        else:
            rows = []
            for rep in reports[:8]:
                state = rep.get("state", {})
                rows.append(
                    {
                        "Report ID": rep.get("thread_id"),
                        "Status": status_label(rep.get("status")),
                        "Current step": rep.get("current_node") or "—",
                        "Authority": state.get("authority_name") or "Pending",
                        "Updated": format_timestamp(rep.get("updated_at")),
                    }
                )
            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                width="stretch",
                alt="Recent LangGraph workflow runs and statuses",
            )


render_dashboard_live()
