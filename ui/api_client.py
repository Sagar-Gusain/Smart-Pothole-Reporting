"""Simple Python client connecting Streamlit to the existing FastAPI backend (:8001).

All calls go to the unchanged FastAPI bridge in api/server.py:
- REST API: http://127.0.0.1:8001/api/...
- WebSocket: ws://127.0.0.1:8001/ws/detect
"""

from __future__ import annotations

import base64
import json
import os
from datetime import datetime
from typing import Any

import requests
from websockets.sync.client import connect as ws_connect

API_BASE_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8001").rstrip("/")
WS_BASE_URL = (
    API_BASE_URL.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
)
REQUEST_TIMEOUT = 10

# Reference coordinates (India Gate, New Delhi) used only as an optional test default
DEFAULT_TEST_LAT = 28.6129332
DEFAULT_TEST_LNG = 77.2294928

WORKFLOW_STEPS = [
    ("detect_pothole", "Pothole detection", "YOLO11n-seg + OpenCV"),
    ("location_agent", "Location lookup", "OpenCage MCP reverse geocoding"),
    ("authority_agent", "Authority identification", "Tavily MCP + Groq LLM"),
    ("mail_agent", "Email drafting", "Groq formal complaint writer"),
    ("verify_email", "Email verification", "Syntax + DNS MX validation"),
    ("human_approval", "Human approval", "LangGraph interrupt review gate"),
    ("send_email", "Email submission", "Gmail MCP dispatch"),
]


def _request(method: str, path: str, **kwargs: Any) -> tuple[Any, str | None]:
    """Run an HTTP request and return (data, error_message)."""
    url = f"{API_BASE_URL}{path}"
    try:
        response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            return None, f"{detail} (HTTP {response.status_code})"
        return response.json(), None
    except requests.ConnectionError:
        return (
            None,
            f"Cannot reach FastAPI backend at {API_BASE_URL}. "
            "Start it with: uvicorn api.server:app --host 127.0.0.1 --port 8001",
        )
    except Exception as exc:
        return None, str(exc)


def get_health() -> tuple[dict[str, Any] | None, str | None]:
    return _request("GET", "/api/health")


def get_dashboard() -> tuple[dict[str, Any] | None, str | None]:
    return _request("GET", "/api/dashboard")


def get_detections() -> tuple[list[dict[str, Any]], str | None]:
    data, err = _request("GET", "/api/detections")
    if err or not data:
        return [], err
    return data.get("detections", []), None


def delete_detection(detection_id: str) -> tuple[bool, str | None]:
    _, err = _request("DELETE", f"/api/detections/{detection_id}")
    return err is None, err


def get_reports() -> tuple[list[dict[str, Any]], str | None]:
    data, err = _request("GET", "/api/reports")
    if err or not data:
        return [], err
    return data.get("reports", []), None


def start_report(
    *,
    detection_id: str | None = None,
    use_reference_video: bool = False,
    latitude: float | None = None,
    longitude: float | None = None,
    conf_threshold: float = 0.25,
    frame_step: int = 1,
) -> tuple[dict[str, Any] | None, str | None]:
    payload = {
        "detection_id": detection_id,
        "use_reference_video": use_reference_video,
        "latitude": latitude,
        "longitude": longitude,
        "conf_threshold": conf_threshold,
        "frame_step": frame_step,
    }
    return _request("POST", "/api/reports/start", json=payload)


def submit_decision(
    thread_id: str,
    *,
    approved: bool,
    feedback: str = "",
) -> tuple[dict[str, Any] | None, str | None]:
    return _request(
        "POST",
        f"/api/reports/{thread_id}/decision",
        json={"approved": approved, "feedback": feedback},
    )


def detect_frame_via_ws(
    image_bytes: bytes,
    *,
    conf_threshold: float = 0.25,
    latitude: float | None = None,
    longitude: float | None = None,
    accuracy: float | None = None,
    save_on_detect: bool = True,
    auto_report: bool = False,
) -> tuple[dict[str, Any] | None, str | None]:
    """Send one JPEG/PNG image to FastAPI's existing /ws/detect WebSocket."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "frame": f"data:image/jpeg;base64,{b64}",
        "conf_threshold": conf_threshold,
        "save_on_detect": save_on_detect,
        "force_save": save_on_detect,
        "auto_report": auto_report,
        "include_annotated_jpeg": True,
        "latitude": latitude,
        "longitude": longitude,
        "accuracy": accuracy,
        "timestamp": datetime.now().isoformat(),
    }
    try:
        with ws_connect(f"{WS_BASE_URL}/ws/detect", open_timeout=5) as ws:
            ws.send(json.dumps(payload))
            raw = ws.recv(timeout=30)
        msg = json.loads(raw)
        if msg.get("type") == "error":
            return None, msg.get("error", "YOLO detection error.")
        return msg, None
    except Exception as exc:
        return None, f"WebSocket detection failed: {exc}"


def build_image_url(relative_path: str | None) -> str | None:
    if not relative_path:
        return None
    if relative_path.startswith(("http://", "https://", "data:")):
        return relative_path
    return f"{API_BASE_URL}{relative_path}"


def decode_data_url(data_url: str | None) -> bytes | None:
    if not data_url:
        return None
    raw = data_url.split(",", 1)[1] if "," in data_url else data_url
    try:
        return base64.b64decode(raw)
    except Exception:
        return None


def format_timestamp(ts: str | None) -> str:
    if not ts:
        return "—"
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return str(ts)


def format_coords(lat: float | None, lng: float | None) -> str:
    if lat is None or lng is None:
        return "No GPS"
    return f"{lat:.6f}, {lng:.6f}"


def status_label(status: str | None) -> str:
    labels = {
        "detected": "Detected",
        "in_progress": "In progress",
        "running": "Running",
        "starting": "Starting",
        "pending_approval": "Pending approval",
        "awaiting_approval": "Awaiting approval",
        "submitted": "Submitted",
        "completed": "Completed",
        "rejected": "Cancelled",
        "error": "Error",
        "no_detection": "No pothole",
        "revision": "Revising draft",
        "pending": "Pending",
    }
    return labels.get(status or "", str(status or "Unknown").replace("_", " ").title())
