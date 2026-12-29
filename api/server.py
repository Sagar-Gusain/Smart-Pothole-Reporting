"""Thin FastAPI + WebSocket gateway wrapping the existing backend untouched.

This module intentionally does NOT modify any existing file in agents/, graph/,
clients/, or mcp_servers/. It imports and exposes:
  - agents.detection_agent._get_model / MODEL_PATH / OUTPUT_DIR / REFERENCE_VIDEO_PATH
  - graph.workflow.build_workflow (LangGraph multi-agent workflow + interrupt/resume)

Run with:
  .\\.venv\\Scripts\\python.exe -m uvicorn api.server:app --host 127.0.0.1 --port 8001 --reload
(Uses port 8001 so it does not collide with mcp_servers/opencage_server.py on port 8000.)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import socket
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import httpx2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _ensure_reachable_mlflow() -> None:
    """Prevent import-time hang in graph.workflow when MLflow UI server is stopped.

    Does NOT modify graph/workflow.py. When MLFLOW_TRACKING_URI is an unreachable
    HTTP server, falls back to the existing local sqlite:///mlflow_315.db store.
    """
    uri = os.getenv("MLFLOW_TRACKING_URI", "").strip()
    if uri.startswith(("http://127.0.0.1:", "http://localhost:")):
        try:
            host_port = uri.split("://", 1)[1].split("/", 1)[0]
            host, port_str = host_port.rsplit(":", 1)
            with socket.create_connection((host, int(port_str)), timeout=0.4):
                return
        except OSError:
            local_db = BASE_DIR / "mlflow_315.db"
            if local_db.is_file():
                os.environ["MLFLOW_TRACKING_URI"] = f"sqlite:///{local_db.as_posix()}"


_ensure_reachable_mlflow()

from agents import detection_agent
from graph.workflow import build_workflow
OUTPUT_DIR = detection_agent.OUTPUT_DIR
DATA_DIR = BASE_DIR / "api_data"
STORE_FILE = DATA_DIR / "store.json"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
OPENCAGE_MCP_URL = os.getenv("OPENCAGE_MCP_URL", "http://127.0.0.1:8000/mcp")
TOKEN_FILE = BASE_DIR / "token.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

WORKFLOW_STAGES = [
    "detect_pothole",
    "location_agent",
    "authority_agent",
    "mail_agent",
    "verify_email",
    "human_approval",
    "send_email",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_filename(path_str: str | None) -> str | None:
    if not path_str:
        return None
    try:
        p = Path(path_str).resolve()
        out_root = OUTPUT_DIR.resolve()
        if out_root in p.parents and p.is_file():
            return f"/outputs/{p.name}"
    except OSError:
        return None
    return None


def _make_json_safe(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, dict):
        return {str(k): _make_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_json_safe(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)


class LocalStore:
    """Thread-safe JSON store for detection history and workflow report records."""

    def __init__(self, file_path: Path):
        self._path = file_path
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {"detections": [], "reports": []}
        self._load()

    def _load(self) -> None:
        if self._path.is_file():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._data["detections"] = list(raw.get("detections", []))
                    self._data["reports"] = list(raw.get("reports", []))
            except (json.JSONDecodeError, OSError):
                pass

    def _save(self) -> None:
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp.replace(self._path)

    def add_detection(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._data["detections"].insert(0, record)
            # Keep history bounded cleanly
            self._data["detections"] = self._data["detections"][:500]
            self._save()
            return record

    def list_detections(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._data["detections"])

    def get_detection(self, detection_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._data["detections"]:
                if item.get("id") == detection_id:
                    return dict(item)
            return None

    def update_detection(self, detection_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for idx, item in enumerate(self._data["detections"]):
                if item.get("id") == detection_id:
                    updated = {**item, **patch}
                    self._data["detections"][idx] = updated
                    self._save()
                    return dict(updated)
            return None

    def delete_detection(self, detection_id: str) -> bool:
        with self._lock:
            before = len(self._data["detections"])
            self._data["detections"] = [
                d for d in self._data["detections"] if d.get("id") != detection_id
            ]
            if len(self._data["detections"]) != before:
                self._save()
                return True
            return False

    def upsert_report(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            thread_id = record["thread_id"]
            for idx, item in enumerate(self._data["reports"]):
                if item.get("thread_id") == thread_id:
                    self._data["reports"][idx] = record
                    self._save()
                    return dict(record)
            self._data["reports"].insert(0, record)
            self._data["reports"] = self._data["reports"][:200]
            self._save()
            return dict(record)

    def get_report(self, thread_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._data["reports"]:
                if item.get("thread_id") == thread_id:
                    return dict(item)
            return None

    def list_reports(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._data["reports"])

    def metrics(self) -> dict[str, int]:
        with self._lock:
            detections = self._data["detections"]
            reports = self._data["reports"]
            total_potholes = sum(int(d.get("pothole_count", 0)) for d in detections)
            reports_generated = sum(
                1
                for r in reports
                if r.get("state", {}).get("email_generated")
                or r.get("status") in {"awaiting_approval", "submitted", "rejected"}
            )
            pending_approvals = sum(
                1 for r in reports if r.get("status") == "awaiting_approval"
            )
            submitted_reports = sum(
                1 for r in reports if r.get("status") == "submitted"
            )
            return {
                "total_potholes_detected": total_potholes,
                "detection_events": len(detections),
                "reports_generated": reports_generated,
                "pending_approvals": pending_approvals,
                "submitted_reports": submitted_reports,
            }


class ConnectionManager:
    """Broadcast real-time workflow & dashboard updates over WebSocket."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def broadcast(self, event: str, payload: dict[str, Any]) -> None:
        message = json.dumps({"event": event, "data": _make_json_safe(payload), "ts": _utc_now()})
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_text(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._connections.discard(ws)


store = LocalStore(STORE_FILE)
ws_manager = ConnectionManager()
# Shared compiled graph instance backed by LangGraph's InMemorySaver checkpointer
graph_app = build_workflow()
_running_tasks: dict[str, asyncio.Task[None]] = {}


def _build_initial_stages() -> dict[str, dict[str, Any]]:
    return {
        stage: {"status": "pending", "updated_at": None, "summary": None}
        for stage in WORKFLOW_STAGES
    }


def _summarize_node_output(node_name: str, update: dict[str, Any]) -> str:
    if node_name == "detect_pothole":
        if update.get("error"):
            return str(update["error"])
        if update.get("pothole_detected"):
            return (
                f"{update.get('pothole_count', 0)} pothole(s) "
                f"(max conf {update.get('max_confidence', 0):.2f})"
            )
        return "No pothole detected"
    if node_name == "location_agent":
        if update.get("location_error"):
            return str(update["location_error"])
        loc = update.get("location_details")
        if isinstance(loc, dict):
            return str(loc.get("formatted_address") or "Location resolved")
        return "Location resolved"
    if node_name == "authority_agent":
        if update.get("authority_error"):
            return str(update["authority_error"])
        if update.get("authority_found"):
            name = update.get("authority_name") or "Authority"
            email = update.get("authority_email") or ""
            return f"{name} ({email})" if email else name
        return "Authority not found"
    if node_name == "mail_agent":
        if update.get("mail_error"):
            return str(update["mail_error"])
        return str(update.get("email_subject") or "Email draft generated")
    if node_name == "verify_email":
        if update.get("verification_error"):
            return str(update["verification_error"])
        if update.get("email_verified"):
            return f"Verified: {update.get('verified_email', '')}"
        return "Verification failed"
    if node_name == "human_approval":
        if update.get("human_approved"):
            return "Approved by human reviewer"
        if update.get("approval_feedback"):
            return f"Revision requested: {update.get('approval_feedback')}"
        return "Cancelled by human reviewer"
    if node_name == "send_email":
        if update.get("error") or update.get("send_error"):
            return str(update.get("error") or update.get("send_error"))
        if update.get("email_sent"):
            msg_id = update.get("email_message_id") or ""
            return f"Sent via Gmail MCP{f' (ID: {msg_id})' if msg_id else ''}"
        return "Sending failed"
    if node_name == "handle_error":
        return f"{update.get('error_node', 'unknown')}: {update.get('error', 'Error')}"
    return "Completed"


def _node_has_error(node_name: str, update: dict[str, Any]) -> bool:
    if update.get("error"):
        return True
    err_map = {
        "location_agent": "location_error",
        "authority_agent": "authority_error",
        "mail_agent": "mail_error",
        "verify_email": "verification_error",
        "send_email": "send_error",
    }
    key = err_map.get(node_name)
    return bool(key and update.get(key))


async def _drive_workflow(thread_id: str, graph_input: Any, is_resume: bool = False) -> None:
    """Stream actual LangGraph node updates and broadcast real state over WebSocket."""
    config = {"configurable": {"thread_id": thread_id}}
    report = store.get_report(thread_id)
    if not report:
        return

    report["status"] = "running"
    report["updated_at"] = _utc_now()
    if is_resume:
        # Reset downstream stage display when resuming from human approval
        stages = report.setdefault("stages", _build_initial_stages())
        stages["human_approval"] = {
            "status": "running",
            "updated_at": _utc_now(),
            "summary": "Processing human decision...",
        }
        report["interrupt_payload"] = None
    store.upsert_report(report)

    await ws_manager.broadcast(
        "workflow_started" if not is_resume else "workflow_resumed",
        {"report": report},
    )
    await ws_manager.broadcast("dashboard_updated", store.metrics())

    try:
        async for chunk in graph_app.astream(
            graph_input, config=config, stream_mode="updates"
        ):
            if not isinstance(chunk, dict):
                continue

            for node_name, node_update in chunk.items():
                if node_name == "__interrupt__":
                    interrupt_list = node_update if isinstance(node_update, (list, tuple)) else [node_update]
                    raw_val = None
                    if interrupt_list:
                        first = interrupt_list[0]
                        raw_val = getattr(first, "value", first)
                    payload = _make_json_safe(raw_val) if raw_val is not None else {}
                    if isinstance(payload, dict) and payload.get("annotated_image_path"):
                        payload["annotated_image_url"] = _safe_filename(
                            str(payload["annotated_image_path"])
                        )
                    report["status"] = "awaiting_approval"
                    report["current_node"] = "human_approval"
                    report["interrupt_payload"] = payload
                    report["updated_at"] = _utc_now()
                    stages = report.setdefault("stages", _build_initial_stages())
                    stages["human_approval"] = {
                        "status": "awaiting_approval",
                        "updated_at": _utc_now(),
                        "summary": "Awaiting explicit human approval",
                    }
                    store.upsert_report(report)
                    await ws_manager.broadcast("awaiting_approval", {"report": report})
                    await ws_manager.broadcast("dashboard_updated", store.metrics())
                    continue

                if not isinstance(node_update, dict):
                    continue

                safe_update = _make_json_safe(node_update)
                report["state"] = {**report.get("state", {}), **safe_update}
                if report["state"].get("annotated_image_path"):
                    report["annotated_image_url"] = _safe_filename(
                        str(report["state"]["annotated_image_path"])
                    )
                report["current_node"] = node_name
                report["updated_at"] = _utc_now()

                has_err = _node_has_error(node_name, safe_update)
                stages = report.setdefault("stages", _build_initial_stages())

                if node_name == "handle_error":
                    report["status"] = "error"
                    report["error"] = safe_update.get("error")
                    report["error_node"] = safe_update.get("error_node")
                    err_node = safe_update.get("error_node")
                    if err_node in stages:
                        stages[err_node]["status"] = "error"
                        stages[err_node]["summary"] = safe_update.get("error")
                else:
                    stage_status = "error" if has_err else "completed"
                    if node_name == "human_approval":
                        if safe_update.get("human_approved"):
                            stage_status = "completed"
                        elif safe_update.get("approval_feedback"):
                            stage_status = "revision"
                            # Reset mail & verify badges while regenerating
                            for s_key in ("mail_agent", "verify_email"):
                                stages[s_key] = {
                                    "status": "pending",
                                    "updated_at": _utc_now(),
                                    "summary": "Regenerating with feedback...",
                                }
                        else:
                            stage_status = "rejected"
                            report["status"] = "rejected"

                    stages[node_name] = {
                        "status": stage_status,
                        "updated_at": _utc_now(),
                        "summary": _summarize_node_output(node_name, safe_update),
                    }

                store.upsert_report(report)
                await ws_manager.broadcast(
                    "node_completed",
                    {
                        "thread_id": thread_id,
                        "node": node_name,
                        "update": safe_update,
                        "report": report,
                    },
                )

        # Final status check from authoritative LangGraph snapshot
        final_state = report.get("state", {})
        if report["status"] not in {"awaiting_approval", "error", "rejected"}:
            if final_state.get("email_sent"):
                report["status"] = "submitted"
            elif final_state.get("error"):
                report["status"] = "error"
                report["error"] = final_state.get("error")
                report["error_node"] = final_state.get("error_node")
            elif final_state.get("pothole_detected") is False:
                report["status"] = "no_detection"
            else:
                report["status"] = "completed"
            report["updated_at"] = _utc_now()
            store.upsert_report(report)

        if report.get("detection_id"):
            det_status_map = {
                "awaiting_approval": "pending_approval",
                "submitted": "submitted",
                "rejected": "rejected",
                "error": "error",
                "no_detection": "no_detection",
            }
            det_status = det_status_map.get(report["status"], "in_progress")
            store.update_detection(
                report["detection_id"],
                {"report_id": thread_id, "status": det_status},
            )

        await ws_manager.broadcast("workflow_completed", {"report": report})
        await ws_manager.broadcast("dashboard_updated", store.metrics())

    except Exception as exc:
        report["status"] = "error"
        report["error"] = str(exc)
        report["error_node"] = report.get("current_node") or "workflow"
        report["updated_at"] = _utc_now()
        store.upsert_report(report)
        if report.get("detection_id"):
            store.update_detection(
                report["detection_id"],
                {"report_id": thread_id, "status": "error"},
            )
        await ws_manager.broadcast(
            "workflow_error",
            {"thread_id": thread_id, "error": str(exc), "report": report},
        )
        await ws_manager.broadcast("dashboard_updated", store.metrics())
    finally:
        _running_tasks.pop(thread_id, None)


def _decode_base64_frame(data_url_or_b64: str) -> np.ndarray:
    raw = data_url_or_b64.split(",", 1)[1] if "," in data_url_or_b64 else data_url_or_b64
    buf = np.frombuffer(base64.b64decode(raw), dtype=np.uint8)
    frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Failed to decode image frame.")
    return frame


def _run_yolo_on_frame(
    frame: np.ndarray,
    conf_threshold: float,
    include_annotated_jpeg: bool = False,
) -> dict[str, Any]:
    """Run the existing trained YOLO11n-seg model synchronously (call via to_thread)."""
    model = detection_agent._get_model()
    started = time.perf_counter()
    result = model.predict(frame, conf=conf_threshold, verbose=False)[0]
    inference_ms = round((time.perf_counter() - started) * 1000.0, 1)

    height, width = frame.shape[:2]
    detections: list[dict[str, Any]] = []
    boxes = result.boxes
    masks = result.masks
    names = result.names or {}

    if boxes is not None and len(boxes) > 0:
        xyxy_list = boxes.xyxy.cpu().numpy().tolist()
        conf_list = boxes.conf.cpu().numpy().tolist()
        cls_list = boxes.cls.cpu().numpy().tolist()
        mask_polys = masks.xyn if masks is not None else None

        for idx, (xyxy, conf, cls_id) in enumerate(zip(xyxy_list, conf_list, cls_list)):
            x1, y1, x2, y2 = xyxy
            polygon: list[list[float]] = []
            if mask_polys is not None and idx < len(mask_polys):
                pts = mask_polys[idx]
                if pts is not None and len(pts) > 2:
                    # Downsample very dense contours for low WebSocket payload size
                    step = max(1, len(pts) // 80)
                    polygon = [
                        [round(float(px), 4), round(float(py), 4)]
                        for px, py in pts[::step]
                    ]
            detections.append(
                {
                    "id": idx,
                    "label": str(names.get(int(cls_id), "Pothole")),
                    "confidence": round(float(conf), 4),
                    "box": [
                        round(x1 / width, 4),
                        round(y1 / height, 4),
                        round(x2 / width, 4),
                        round(y2 / height, 4),
                    ],
                    "polygon": polygon,
                }
            )

    annotated_frame = result.plot() if detections else None
    annotated_b64 = None
    if include_annotated_jpeg and annotated_frame is not None:
        ok, encoded = cv2.imencode(
            ".jpg", annotated_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
        )
        if ok:
            annotated_b64 = "data:image/jpeg;base64," + base64.b64encode(encoded.tobytes()).decode("ascii")

    return {
        "frame_width": width,
        "frame_height": height,
        "inference_ms": inference_ms,
        "pothole_count": len(detections),
        "max_confidence": max((d["confidence"] for d in detections), default=0.0),
        "detections": detections,
        "annotated_jpeg": annotated_b64,
        "_annotated_bgr": annotated_frame,
    }


def _save_snapshot_files(raw_frame: np.ndarray, annotated_bgr: np.ndarray, det_id: str) -> tuple[str, str]:
    raw_path = OUTPUT_DIR / f"live_raw_{det_id}.jpg"
    ann_path = OUTPUT_DIR / f"live_annotated_{det_id}.jpg"
    cv2.imwrite(str(raw_path), raw_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    cv2.imwrite(str(ann_path), annotated_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    return str(raw_path), str(ann_path)


async def _check_opencage_status() -> bool:
    try:
        async with httpx2.AsyncClient(timeout=1.5) as client:
            # Any HTTP response (even 400/405/406) means the server is listening
            resp = await client.get(OPENCAGE_MCP_URL)
            return resp.status_code < 500
    except Exception:
        return False


class StartReportRequest(BaseModel):
    detection_id: str | None = None
    image_path: str | None = None
    use_reference_video: bool = False
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    conf_threshold: float = Field(default=0.25, ge=0.05, le=0.95)
    frame_step: int = Field(default=1, ge=1, le=60)


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    feedback: str = ""


app = FastAPI(title="Smart Pothole Reporting API Bridge", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/outputs", StaticFiles(directory=str(OUTPUT_DIR)), name="outputs")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    opencage_online = await _check_opencage_status()
    gmail_ready = TOKEN_FILE.is_file() or bool(os.getenv("GMAIL_ACCESS_TOKEN", "").strip())
    return {
        "status": "ok",
        "yolo_model_found": detection_agent.MODEL_PATH.is_file(),
        "yolo_model_path": str(detection_agent.MODEL_PATH),
        "reference_video_available": Path(detection_agent.REFERENCE_VIDEO_PATH).is_file(),
        "opencage_mcp_online": opencage_online,
        "opencage_mcp_url": OPENCAGE_MCP_URL,
        "gmail_oauth_ready": gmail_ready,
        "groq_key_configured": bool(os.getenv("GROQ_API_KEY", "").strip()),
        "tavily_key_configured": bool(os.getenv("TAVILY_API_KEY", "").strip()),
    }


@app.get("/api/dashboard")
async def dashboard() -> dict[str, Any]:
    return {
        "metrics": store.metrics(),
        "recent_detections": store.list_detections()[:8],
        "reports": store.list_reports()[:12],
        "workflow_stages": WORKFLOW_STAGES,
    }


@app.get("/api/detections")
async def list_detections() -> dict[str, Any]:
    return {"detections": store.list_detections()}


@app.delete("/api/detections/{detection_id}")
async def delete_detection(detection_id: str) -> dict[str, Any]:
    removed = store.delete_detection(detection_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Detection not found.")
    await ws_manager.broadcast("dashboard_updated", store.metrics())
    return {"deleted": True, "id": detection_id}


@app.get("/api/reports")
async def list_reports() -> dict[str, Any]:
    return {"reports": store.list_reports()}


@app.get("/api/reports/{thread_id}")
async def get_report(thread_id: str) -> dict[str, Any]:
    report = store.get_report(thread_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    return report


@app.post("/api/reports/start")
async def start_report(req: StartReportRequest) -> dict[str, Any]:
    video_path: str | None = None
    latitude = req.latitude
    longitude = req.longitude
    frame_step = req.frame_step
    detection_id = req.detection_id
    annotated_image_url = None

    if detection_id:
        det = store.get_detection(detection_id)
        if not det:
            raise HTTPException(status_code=404, detail="Detection record not found.")
        video_path = det.get("raw_image_path") or det.get("annotated_image_path")
        annotated_image_url = det.get("annotated_image_url")
        frame_step = 1
        if latitude is None:
            latitude = det.get("latitude")
        if longitude is None:
            longitude = det.get("longitude")
    elif req.use_reference_video:
        ref = Path(detection_agent.REFERENCE_VIDEO_PATH)
        if not ref.is_file():
            raise HTTPException(status_code=404, detail="Reference video file not found.")
        video_path = str(ref)
        frame_step = req.frame_step if req.frame_step > 1 else 10
    elif req.image_path:
        candidate = Path(req.image_path).resolve()
        if OUTPUT_DIR.resolve() not in candidate.parents or not candidate.is_file():
            raise HTTPException(status_code=400, detail="Invalid image_path.")
        video_path = str(candidate)
        frame_step = 1
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide detection_id, image_path, or use_reference_video=true.",
        )

    if not video_path or not Path(video_path).is_file():
        raise HTTPException(status_code=404, detail="Snapshot or video file is missing on disk.")

    if latitude is None or longitude is None:
        raise HTTPException(
            status_code=400,
            detail="GPS coordinates (latitude and longitude) are required to start the workflow.",
        )

    thread_id = f"report-{uuid.uuid4().hex[:10]}"
    initial_state: dict[str, Any] = {
        "video_path": video_path,
        "latitude": float(latitude),
        "longitude": float(longitude),
        "conf_threshold": float(req.conf_threshold),
        "frame_step": int(frame_step),
    }

    report = {
        "thread_id": thread_id,
        "detection_id": detection_id,
        "source_type": "reference_video" if req.use_reference_video else "live_snapshot",
        "status": "starting",
        "current_node": "detect_pothole",
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        "latitude": float(latitude),
        "longitude": float(longitude),
        "annotated_image_url": annotated_image_url,
        "stages": _build_initial_stages(),
        "state": _make_json_safe(initial_state),
        "interrupt_payload": None,
        "error": None,
        "error_node": None,
    }
    store.upsert_report(report)
    if detection_id:
        store.update_detection(
            detection_id, {"report_id": thread_id, "status": "in_progress"}
        )

    task = asyncio.create_task(_drive_workflow(thread_id, initial_state, is_resume=False))
    _running_tasks[thread_id] = task
    await ws_manager.broadcast("dashboard_updated", store.metrics())

    return {"thread_id": thread_id, "status": "starting", "report": report}


@app.post("/api/reports/{thread_id}/decision")
async def submit_decision(thread_id: str, req: ApprovalDecisionRequest) -> dict[str, Any]:
    report = store.get_report(thread_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    if report.get("status") != "awaiting_approval":
        raise HTTPException(
            status_code=409,
            detail=f"Report is not awaiting approval (current status: {report.get('status')}).",
        )
    if thread_id in _running_tasks:
        raise HTTPException(status_code=409, detail="Workflow is already executing.")

    resume_cmd = Command(
        resume={"approved": bool(req.approved), "feedback": req.feedback.strip()}
    )
    task = asyncio.create_task(_drive_workflow(thread_id, resume_cmd, is_resume=True))
    _running_tasks[thread_id] = task
    return {"thread_id": thread_id, "status": "resuming"}


@app.websocket("/ws/workflows")
async def ws_workflows(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try:
        # Send initial snapshot so UI hydrates immediately
        await websocket.send_text(
            json.dumps(
                {
                    "event": "initial_state",
                    "data": {
                        "metrics": store.metrics(),
                        "reports": store.list_reports()[:20],
                        "detections": store.list_detections()[:50],
                    },
                    "ts": _utc_now(),
                }
            )
        )
        while True:
            # Keep alive; ignore client pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@app.websocket("/ws/detect")
async def ws_detect(websocket: WebSocket) -> None:
    await websocket.accept()
    last_saved_at = 0.0

    try:
        while True:
            raw_text = await websocket.receive_text()
            msg = json.loads(raw_text)
            frame_data = msg.get("frame")
            if not frame_data:
                continue

            conf_threshold = float(msg.get("conf_threshold", 0.25))
            cooldown_sec = float(msg.get("cooldown_sec", 4.0))
            save_on_detect = bool(msg.get("save_on_detect", True))
            auto_report = bool(msg.get("auto_report", False))
            force_save = bool(msg.get("force_save", False))
            include_annotated = bool(msg.get("include_annotated_jpeg", False))
            latitude = msg.get("latitude")
            longitude = msg.get("longitude")
            accuracy = msg.get("accuracy")
            client_ts = msg.get("timestamp") or _utc_now()

            try:
                frame_bgr = await asyncio.to_thread(_decode_base64_frame, frame_data)
                inference = await asyncio.to_thread(
                    _run_yolo_on_frame,
                    frame_bgr,
                    conf_threshold,
                    include_annotated,
                )
            except Exception as exc:
                await websocket.send_text(
                    json.dumps({"type": "error", "error": str(exc), "ts": _utc_now()})
                )
                continue

            annotated_bgr = inference.pop("_annotated_bgr", None)
            saved_detection = None
            now_mono = time.monotonic()

            should_save = (
                inference["pothole_count"] > 0
                and annotated_bgr is not None
                and (force_save or (save_on_detect and (now_mono - last_saved_at) >= cooldown_sec))
            )

            if should_save:
                last_saved_at = now_mono
                det_id = uuid.uuid4().hex[:10]
                raw_path, ann_path = await asyncio.to_thread(
                    _save_snapshot_files, frame_bgr, annotated_bgr, det_id
                )
                saved_detection = {
                    "id": det_id,
                    "timestamp": client_ts,
                    "server_recorded_at": _utc_now(),
                    "pothole_count": inference["pothole_count"],
                    "max_confidence": inference["max_confidence"],
                    "detections": inference["detections"],
                    "latitude": float(latitude) if latitude is not None else None,
                    "longitude": float(longitude) if longitude is not None else None,
                    "accuracy": float(accuracy) if accuracy is not None else None,
                    "raw_image_path": raw_path,
                    "annotated_image_path": ann_path,
                    "annotated_image_url": _safe_filename(ann_path),
                    "raw_image_url": _safe_filename(raw_path),
                    "status": "detected",
                    "report_id": None,
                }
                store.add_detection(saved_detection)
                await ws_manager.broadcast("detection_saved", saved_detection)
                await ws_manager.broadcast("dashboard_updated", store.metrics())

                if (
                    auto_report
                    and latitude is not None
                    and longitude is not None
                    and -90.0 <= float(latitude) <= 90.0
                    and -180.0 <= float(longitude) <= 180.0
                ):
                    thread_id = f"report-{uuid.uuid4().hex[:10]}"
                    initial_state = {
                        "video_path": raw_path,
                        "latitude": float(latitude),
                        "longitude": float(longitude),
                        "conf_threshold": conf_threshold,
                        "frame_step": 1,
                    }
                    report = {
                        "thread_id": thread_id,
                        "detection_id": det_id,
                        "source_type": "live_auto",
                        "status": "starting",
                        "current_node": "detect_pothole",
                        "created_at": _utc_now(),
                        "updated_at": _utc_now(),
                        "latitude": float(latitude),
                        "longitude": float(longitude),
                        "annotated_image_url": _safe_filename(ann_path),
                        "stages": _build_initial_stages(),
                        "state": _make_json_safe(initial_state),
                        "interrupt_payload": None,
                        "error": None,
                        "error_node": None,
                    }
                    store.upsert_report(report)
                    store.update_detection(
                        det_id, {"report_id": thread_id, "status": "in_progress"}
                    )
                    task = asyncio.create_task(
                        _drive_workflow(thread_id, initial_state, is_resume=False)
                    )
                    _running_tasks[thread_id] = task
                    saved_detection = {
                        **saved_detection,
                        "report_id": thread_id,
                        "status": "in_progress",
                    }

            await websocket.send_text(
                json.dumps(
                    {
                        "type": "detection_result",
                        "timestamp": client_ts,
                        "saved_detection": _make_json_safe(saved_detection),
                        **inference,
                    }
                )
            )
    except WebSocketDisconnect:
        return
    except Exception:
        return


# Serve built frontend bundle when available
if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
