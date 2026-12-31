"""AI workflow page: live LangGraph progress, generated emails, and human approval."""

import streamlit as st

from ui.api_client import (
    WORKFLOW_STEPS,
    build_image_url,
    format_coords,
    format_timestamp,
    get_reports,
    status_label,
    submit_decision,
)

st.caption(
    "Monitor each LangGraph agent step live, review generated complaint emails, "
    "and approve, revise, or cancel before Gmail MCP sends anything."
)


def _step_badge_color(status: str) -> str:
    return {
        "completed": "green",
        "running": "blue",
        "awaiting_approval": "orange",
        "revision": "blue",
        "error": "red",
        "rejected": "gray",
    }.get(status, "gray")


@st.fragment(run_every="3s")
def render_workflow_live() -> None:
    reports, err = get_reports()
    if err:
        st.error(err, title="Could not load workflow runs")
        return

    if not reports:
        st.info(
            "No AI workflow runs yet. Start one from Live detection or Detection history.",
            icon=":material/info:",
        )
        if st.button(
            "Go to live detection",
            icon=":material/photo_camera:",
            type="primary",
            key="wf_empty_go_detect",
        ):
            st.switch_page("app_pages/live_detection.py")
        return

    report_ids = [r["thread_id"] for r in reports]
    default_id = st.session_state.selected_report_id
    if default_id not in report_ids:
        default_id = report_ids[0]
        st.session_state.selected_report_id = default_id

    chosen_id = st.selectbox(
        "Select workflow run",
        options=report_ids,
        index=report_ids.index(default_id),
        format_func=lambda tid: next(
            (
                f"{tid} — {status_label(r.get('status'))}"
                for r in reports
                if r["thread_id"] == tid
            ),
            tid,
        ),
        key="wf_selected_dropdown",
    )
    st.session_state.selected_report_id = chosen_id

    report = next(r for r in reports if r["thread_id"] == chosen_id)
    state = report.get("state", {})
    stages = report.get("stages", {})
    interrupt_payload = report.get("interrupt_payload")

    # Summary header
    with st.container(border=True):
        h1, h2 = st.columns([3, 1], vertical_alignment="center")
        with h1:
            st.markdown(f"**Report ID:** `{report['thread_id']}`")
            st.caption(
                f"GPS: {format_coords(report.get('latitude'), report.get('longitude'))}  \n"
                f"Started: {format_timestamp(report.get('created_at'))} · "
                f"Updated: {format_timestamp(report.get('updated_at'))}"
            )
        with h2:
            st.badge(
                status_label(report.get("status")),
                color=_step_badge_color(report.get("status", "")),
            )

        if report.get("error"):
            st.error(
                f"**{report.get('error_node') or 'workflow'}:** {report['error']}",
                title="Workflow stopped with an error",
            )

        if state.get("email_message_id"):
            st.success(
                f"Email sent via Gmail MCP (message ID: `{state['email_message_id']}`)",
                icon=":material/mark_email_read:",
            )

    # Human approval form when paused at interrupt()
    if report.get("status") == "awaiting_approval" and interrupt_payload:
        with st.card(
            "Human approval required",
            icon=":material/verified_user:",
            caption="LangGraph workflow is paused until you decide",
        ):
            info_col, img_col = st.columns([3, 2], gap="medium")
            with info_col:
                st.markdown(
                    f"**Authority:** {interrupt_payload.get('authority_name') or '—'}  \n"
                    f"**Recipient email:** `{interrupt_payload.get('authority_email') or '—'}`  \n"
                    f"**Location:** {(interrupt_payload.get('location_details') or {}).get('formatted_address') if isinstance(interrupt_payload.get('location_details'), dict) else interrupt_payload.get('location_details') or '—'}"
                )
            with img_col:
                img_url = build_image_url(
                    interrupt_payload.get("annotated_image_url")
                    or report.get("annotated_image_url")
                )
                if img_url:
                    st.image(
                        img_url,
                        alt="Annotated pothole evidence attached to report",
                        width="stretch",
                    )

            st.text_input(
                "Email subject",
                value=interrupt_payload.get("email_subject") or "",
                disabled=True,
                key=f"subj_{chosen_id}",
            )
            st.text_area(
                "Generated email body",
                value=interrupt_payload.get("email_body") or "",
                height=220,
                disabled=True,
                key=f"body_{chosen_id}",
            )

            feedback = st.text_area(
                "Revision feedback (only needed if requesting edits)",
                placeholder="Example: Make the email shorter and remove markdown asterisks.",
                key=f"fb_{chosen_id}",
            )

            b1, b2, b3 = st.columns(3)
            with b1:
                if st.button(
                    "Approve and send",
                    icon=":material/send:",
                    type="primary",
                    width="stretch",
                    key=f"approve_{chosen_id}",
                ):
                    _, d_err = submit_decision(chosen_id, approved=True, feedback="")
                    if d_err:
                        st.error(d_err, title="Approval failed")
                    else:
                        st.toast("Approved! Sending email via Gmail MCP...")
                        st.rerun()
            with b2:
                if st.button(
                    "Request revision",
                    icon=":material/edit:",
                    width="stretch",
                    key=f"revise_{chosen_id}",
                    disabled=not feedback.strip(),
                ):
                    _, d_err = submit_decision(
                        chosen_id, approved=False, feedback=feedback.strip()
                    )
                    if d_err:
                        st.error(d_err, title="Revision request failed")
                    else:
                        st.toast("Sent feedback back to AI mail agent.")
                        st.rerun()
            with b3:
                if st.button(
                    "Reject / cancel",
                    icon=":material/cancel:",
                    width="stretch",
                    key=f"reject_{chosen_id}",
                ):
                    _, d_err = submit_decision(chosen_id, approved=False, feedback="")
                    if d_err:
                        st.error(d_err, title="Cancel failed")
                    else:
                        st.toast("Report cancelled. No email sent.")
                        st.rerun()

    # Step-by-step agent pipeline progress
    with st.card(
        "LangGraph agent progress",
        icon=":material/account_tree:",
        caption="Live updates from your backend workflow",
    ):
        for idx, (step_key, title, subtitle) in enumerate(WORKFLOW_STEPS, start=1):
            info = stages.get(step_key, {})
            step_status = info.get("status", "pending")
            summary = info.get("summary")

            with st.container(border=True):
                c_left, c_right = st.columns([4, 1], vertical_alignment="center")
                with c_left:
                    st.markdown(f"**{idx}. {title}** — {subtitle}")
                    if summary:
                        st.caption(summary)
                with c_right:
                    st.badge(
                        status_label(step_status),
                        color=_step_badge_color(step_status),
                    )

    # Full details snapshot for transparency
    if state.get("authority_name") or state.get("email_subject"):
        with st.card(
            "Report details",
            icon=":material/description:",
            caption="Actual values returned by your agents",
        ):
            loc = state.get("location_details")
            loc_text = (
                loc.get("formatted_address") if isinstance(loc, dict) else str(loc or "—")
            )
            st.markdown(
                f"**Location:** {loc_text}  \n"
                f"**Authority:** {state.get('authority_name') or '—'}  \n"
                f"**Authority email:** `{state.get('verified_email') or state.get('authority_email') or '—'}`  \n"
                f"**Email verification:** {state.get('verification_source') or '—'}"
            )
            if state.get("authority_source"):
                st.caption(f"Authority source: {state['authority_source']}")
            if state.get("email_subject") and report.get("status") != "awaiting_approval":
                st.divider()
                st.markdown(f"**Subject:** {state.get('email_subject')}")
                st.text(state.get("email_body") or "")


render_workflow_live()
