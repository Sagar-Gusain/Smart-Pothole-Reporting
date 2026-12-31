"""Live detection page: webcam snapshot or image upload sent to FastAPI WS /ws/detect."""

import streamlit as st

from ui.api_client import (
    DEFAULT_TEST_LAT,
    DEFAULT_TEST_LNG,
    build_image_url,
    decode_data_url,
    detect_frame_via_ws,
    format_coords,
    start_report,
)

st.caption(
    "Capture a road frame from your webcam or upload an image to run YOLO11n-seg "
    "through your existing FastAPI WebSocket (/ws/detect)."
)

# Settings and GPS inputs side by side
settings_col, gps_col = st.columns(2, gap="medium")

with settings_col.card(
    "Detection settings",
    icon=":material/tune:",
    caption="Controls sent to YOLO11n-seg",
):
    conf_threshold = st.slider(
        "Confidence threshold",
        min_value=0.10,
        max_value=0.85,
        value=0.25,
        step=0.05,
        help="Minimum confidence required for a pothole detection.",
    )
    save_to_history = st.toggle(
        "Save detected snapshot to history",
        value=True,
    )
    auto_start_workflow = st.toggle(
        "Automatically start AI workflow when pothole is found",
        value=False,
    )

with gps_col.card(
    "GPS coordinates",
    icon=":material/location_on:",
    caption="Attached to saved detection and report",
):
    lat_col, lng_col = st.columns(2)
    with lat_col:
        lat_val = st.number_input(
            "Latitude",
            value=float(st.session_state.gps_lat),
            format="%.6f",
            min_value=-90.0,
            max_value=90.0,
        )
    with lng_col:
        lng_val = st.number_input(
            "Longitude",
            value=float(st.session_state.gps_lng),
            format="%.6f",
            min_value=-180.0,
            max_value=180.0,
        )
    st.session_state.gps_lat = lat_val
    st.session_state.gps_lng = lng_val

    if st.button(
        "Use reference coordinates (India Gate, New Delhi)",
        icon=":material/my_location:",
        width="stretch",
        key="det_use_ref_gps",
    ):
        st.session_state.gps_lat = DEFAULT_TEST_LAT
        st.session_state.gps_lng = DEFAULT_TEST_LNG
        st.rerun()

# Input source selection
mode = st.segmented_control(
    "Input source",
    ["Webcam snapshot", "Upload image", "Reference video"],
    default="Webcam snapshot",
    required=True,
)

image_bytes: bytes | None = None

if mode == "Webcam snapshot":
    cam_file = st.camera_input(
        "Take a road photo with your webcam",
        help="Allow camera permission in your browser, then click Take Photo.",
    )
    if cam_file is not None:
        image_bytes = cam_file.getvalue()

elif mode == "Upload image":
    uploaded = st.file_uploader(
        "Upload a road image (JPG or PNG)",
        type=["jpg", "jpeg", "png"],
    )
    if uploaded is not None:
        image_bytes = uploaded.getvalue()

elif mode == "Reference video":
    with st.card(
        "Run on reference video",
        icon=":material/movie:",
        caption="Uses 13834838_1920_1080_30fps.mp4 through your main LangGraph workflow",
    ):
        st.caption(
            f"Coordinates to attach: `{format_coords(st.session_state.gps_lat, st.session_state.gps_lng)}`"
        )
        if st.button(
            "Start workflow on reference video",
            icon=":material/play_arrow:",
            type="primary",
            key="run_ref_video_btn",
        ):
            res, err = start_report(
                use_reference_video=True,
                latitude=st.session_state.gps_lat,
                longitude=st.session_state.gps_lng,
                conf_threshold=conf_threshold,
                frame_step=10,
            )
            if err or not res:
                st.error(err or "Failed to start workflow.", title="Workflow error")
            else:
                st.session_state.selected_report_id = res["thread_id"]
                st.success(
                    f"Started workflow `{res['thread_id']}`. Redirecting to AI workflow...",
                    icon=":material/check_circle:",
                )
                st.switch_page("app_pages/ai_workflow.py")

# Send webcam/uploaded frame over FastAPI WS /ws/detect
if image_bytes is not None:
    if st.button(
        "Run YOLO detection",
        icon=":material/search:",
        type="primary",
        key="run_yolo_ws_btn",
    ):
        with st.spinner("Sending frame to YOLO11n-seg via WebSocket (/ws/detect)..."):
            result, err = detect_frame_via_ws(
                image_bytes,
                conf_threshold=conf_threshold,
                latitude=st.session_state.gps_lat,
                longitude=st.session_state.gps_lng,
                accuracy=st.session_state.gps_accuracy,
                save_on_detect=save_to_history,
                auto_report=auto_start_workflow,
            )
        if err:
            st.error(err, title="Detection failed")
        else:
            st.session_state.last_detection_result = result
            saved = result.get("saved_detection")
            if saved and saved.get("report_id"):
                st.session_state.selected_report_id = saved["report_id"]

# Show latest detection output
last = st.session_state.last_detection_result
if last:
    with st.card(
        "Detection result",
        icon=":material/fact_check:",
        caption="Live response returned by YOLO11n-seg",
    ):
        c1, c2, c3 = st.columns(3)
        c1.metric("Potholes found", last.get("pothole_count", 0), border=True)
        c2.metric(
            "Max confidence",
            f"{last.get('max_confidence', 0) * 100:.1f}%",
            border=True,
        )
        c3.metric(
            "Inference time",
            f"{last.get('inference_ms', 0):.1f} ms",
            border=True,
        )

        saved = last.get("saved_detection")
        annotated_bytes = decode_data_url(last.get("annotated_jpeg"))
        saved_url = build_image_url(saved.get("annotated_image_url")) if saved else None

        if annotated_bytes:
            st.image(
                annotated_bytes,
                caption="Annotated YOLO11n-seg segmentation output",
                alt="Road image with YOLO11n-seg pothole detections and masks",
                width="stretch",
            )
        elif saved_url:
            st.image(
                saved_url,
                caption="Saved annotated detection snapshot",
                alt="Saved road image with pothole detections",
                width="stretch",
            )
        else:
            st.info(
                "No potholes met the current confidence threshold. Try lowering the slider.",
                icon=":material/info:",
            )

        if saved and saved.get("id"):
            if saved.get("report_id"):
                st.success(
                    f"Detection saved and workflow started: `{saved['report_id']}`",
                    icon=":material/check_circle:",
                )
                if st.button(
                    "Open AI workflow",
                    icon=":material/account_tree:",
                    key="open_auto_workflow",
                ):
                    st.session_state.selected_report_id = saved["report_id"]
                    st.switch_page("app_pages/ai_workflow.py")
            elif st.button(
                "Start AI reporting workflow for this pothole",
                icon=":material/send:",
                type="primary",
                key="start_wf_from_det",
            ):
                res, err = start_report(
                    detection_id=saved["id"],
                    latitude=st.session_state.gps_lat,
                    longitude=st.session_state.gps_lng,
                    conf_threshold=conf_threshold,
                )
                if err or not res:
                    st.error(err or "Could not start workflow.", title="Workflow error")
                else:
                    st.session_state.selected_report_id = res["thread_id"]
                    st.switch_page("app_pages/ai_workflow.py")
