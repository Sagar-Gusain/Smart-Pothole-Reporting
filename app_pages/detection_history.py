"""Detection history page: inspect previous detections, delete items, or start reports."""

import pandas as pd
import streamlit as st

from ui.api_client import (
    build_image_url,
    delete_detection,
    format_coords,
    format_timestamp,
    get_detections,
    start_report,
    status_label,
)

st.caption("Browse all previously saved pothole detections and launch AI reports.")

detections, err = get_detections()
if err:
    st.error(err, title="Could not load detection history")
    st.stop()

if not detections:
    st.info(
        "No detections saved yet. Open Live detection to capture your first pothole.",
        icon=":material/info:",
    )
    st.stop()

# Filters
filter_col1, filter_col2 = st.columns([2, 1], vertical_alignment="bottom")
with filter_col1:
    search = st.text_input(
        "Search detections",
        placeholder="Filter by ID, coordinates, or timestamp",
    )
with filter_col2:
    statuses = sorted({d.get("status", "detected") for d in detections})
    selected_status = st.selectbox(
        "Filter by status",
        options=["All"] + statuses,
        format_func=lambda s: "All statuses" if s == "All" else status_label(s),
    )

filtered = []
query = search.strip().lower()
for d in detections:
    if selected_status != "All" and d.get("status") != selected_status:
        continue
    if query:
        haystack = " ".join(
            [
                str(d.get("id", "")),
                format_coords(d.get("latitude"), d.get("longitude")),
                format_timestamp(d.get("timestamp")),
            ]
        ).lower()
        if query not in haystack:
            continue
    filtered.append(d)

# Summary table
table_rows = [
    {
        "ID": d.get("id"),
        "Timestamp": format_timestamp(d.get("timestamp")),
        "Potholes": d.get("pothole_count", 0),
        "Max confidence": f"{d.get('max_confidence', 0) * 100:.1f}%",
        "GPS coordinates": format_coords(d.get("latitude"), d.get("longitude")),
        "Status": status_label(d.get("status")),
        "Report ID": d.get("report_id") or "—",
    }
    for d in filtered
]

st.dataframe(
    pd.DataFrame(table_rows),
    hide_index=True,
    width="stretch",
    alt="Saved pothole detection history table",
)

st.subheader("Detection details and actions")
for det in filtered:
    det_id = det.get("id", "")
    with st.container(border=True):
        c_img, c_meta, c_actions = st.columns([1.2, 2.6, 1.4], vertical_alignment="center")

        with c_img:
            img_url = build_image_url(det.get("annotated_image_url"))
            if img_url:
                st.image(
                    img_url,
                    alt=f"Annotated snapshot for detection {det_id}",
                    width="stretch",
                )
            else:
                st.caption("No snapshot")

        with c_meta:
            st.markdown(
                f"**ID `{det_id}`** — {det.get('pothole_count', 0)} pothole(s) "
                f"({det.get('max_confidence', 0) * 100:.1f}% confidence)"
            )
            st.caption(
                f"Time: {format_timestamp(det.get('timestamp'))}  \n"
                f"GPS: {format_coords(det.get('latitude'), det.get('longitude'))}"
            )
            st.badge(status_label(det.get("status")))

        with c_actions:
            if det.get("report_id"):
                if st.button(
                    "Open report",
                    icon=":material/open_in_new:",
                    key=f"hist_open_{det_id}",
                    width="stretch",
                ):
                    st.session_state.selected_report_id = det["report_id"]
                    st.switch_page("app_pages/ai_workflow.py")
            else:
                if st.button(
                    "Start report",
                    icon=":material/send:",
                    type="primary",
                    key=f"hist_report_{det_id}",
                    width="stretch",
                ):
                    lat = det.get("latitude") or st.session_state.gps_lat
                    lng = det.get("longitude") or st.session_state.gps_lng
                    res, rep_err = start_report(
                        detection_id=det_id,
                        latitude=lat,
                        longitude=lng,
                    )
                    if rep_err or not res:
                        st.error(rep_err or "Failed to start report.", title="Report error")
                    else:
                        st.session_state.selected_report_id = res["thread_id"]
                        st.switch_page("app_pages/ai_workflow.py")

            if st.button(
                "Delete",
                icon=":material/delete:",
                key=f"hist_del_{det_id}",
                width="stretch",
            ):
                ok, del_err = delete_detection(det_id)
                if not ok:
                    st.error(del_err or "Failed to delete detection.", title="Delete error")
                else:
                    st.rerun()
