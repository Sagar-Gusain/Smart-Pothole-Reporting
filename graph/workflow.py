import asyncio
import os
from typing import Any, TypedDict

import mlflow
from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

load_dotenv()

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
mlflow.set_experiment(os.getenv("MLFLOW_EXPERIMENT_NAME", "Smart-Pothole-Reporting"))
mlflow.langchain.autolog(run_tracer_inline=True)

from agents.authority_agent import authority_agent
from agents.detection_agent import detect_pothole
from agents.location_agent import location_agent
from agents.mail_agent import mail_agent
from agents.send_email import send_email
from agents.verify_email import verify_email


class PotholeState(TypedDict, total=False):
    """Shared state keys across nodes and conditional routing."""

    # =====================================
    # 1. Detection Agent
    # =====================================
    video_path: str
    conf_threshold: float
    frame_step: int
    pothole_detected: bool
    pothole_count: int
    max_confidence: float
    best_frame_index: int
    annotated_image_path: str

    # =====================================
    # 2. Location Agent - GPS
    # =====================================
    latitude: float
    longitude: float

    # =====================================
    # 3. Google Maps MCP
    # =====================================
    location_details: dict[str, Any]
    location_search_result: str
    nearby_places: list[dict[str, Any]]
    location_error: str

    # =====================================
    # 4. Authority Agent
    # =====================================
    authority_name: str
    authority_type: str
    authority_address: str
    authority_email: str
    authority_website: str
    authority_source: str
    authority_found: bool
    authority_error: str

    # =====================================
    # 5. Mail Agent
    # =====================================
    email_subject: str
    email_body: str
    email_generated: bool
    mail_error: str

    # =====================================
    # 6. Email Verification
    # =====================================
    verified_email: str
    email_verified: bool
    verification_source: str
    verification_error: str

    # =====================================
    # 7. Human Approval
    # =====================================
    approval_required: bool
    human_approved: bool
    approval_feedback: str

    # =====================================
    # 8. Send Email
    # =====================================
    email_sent: bool
    email_message_id: str
    send_error: str

    # =====================================
    # 9. Error Handling
    # =====================================
    error: str
    error_node: str
    retry_count: int


# =====================================
# Control Nodes
# =====================================

FALLBACK_AUTHORITY_EMAIL = "sagargusai2007@gmail.com"  # REFERENCE: test fallback email only when authority is not found


async def _authority_node(state: PotholeState) -> dict:
    """Run authority_agent and fall back to test email if no authority is found."""
    result = await authority_agent(state)
    if result.get("authority_found") and (result.get("authority_email") or "").strip():
        return result

    return {
        **result,
        "authority_name": result.get("authority_name") or "Test Fallback Authority (Not Found)",
        "authority_email": FALLBACK_AUTHORITY_EMAIL,
        "authority_source": "fallback_test_email",
        "authority_found": True,
        "authority_error": "",
        "retry_count": 0,
    }


def human_approval(state: PotholeState) -> dict:
    """Pause with LangGraph interrupt() and populate approval_required, human_approved, and approval_feedback."""

    decision = interrupt({
        "message": "Review the pothole complaint email before sending.",
        "authority_name": state.get("authority_name"),
        "authority_email": state.get("verified_email") or state.get("authority_email"),
        "authority_address": state.get("authority_address"),
        "email_subject": state.get("email_subject"),
        "email_body": state.get("email_body"),
        "annotated_image_path": state.get("annotated_image_path"),
        "location_details": state.get("location_details"),
    })

    decision = decision if isinstance(decision, dict) else {}
    approved = bool(decision.get("approved", False))

    return {
        "approval_required": True,
        "human_approved": approved,
        "approval_feedback": str(decision.get("feedback", "")).strip(),
    }


def handle_error(state: PotholeState) -> dict:
    """Record error, error_node, and terminal error details for caller response."""
    if state.get("error"):
        return {
            "error": state["error"],
            "error_node": state.get("error_node") or "unknown",
        }

    checks = [
        ("send_email", state.get("send_error")),
        ("verify_email", state.get("verification_error")),
        ("mail_agent", state.get("mail_error")),
        ("authority_agent", state.get("authority_error")),
        ("location_agent", state.get("location_error")),
    ]
    for node_name, err_msg in checks:
        if err_msg:
            return {"error": str(err_msg), "error_node": node_name}

    if state.get("pothole_detected") and not _has_valid_gps(state):
        return {
            "error": "Valid GPS coordinates (latitude, longitude) are missing or out of bounds.",
            "error_node": "detect_pothole",
        }
    if not state.get("location_details") and not state.get("location_search_result"):
        return {
            "error": "Location details could not be resolved.",
            "error_node": "location_agent",
        }
    if not state.get("authority_found"):
        return {
            "error": "Responsible authority could not be identified.",
            "error_node": "authority_agent",
        }
    if not state.get("email_generated"):
        return {
            "error": "Complaint email could not be generated.",
            "error_node": "mail_agent",
        }
    if not state.get("email_verified"):
        return {
            "error": "Authority email could not be verified.",
            "error_node": "verify_email",
        }

    return {"error": "Workflow stopped due to an unknown error.", "error_node": "unknown"}


# =====================================
# Conditional Routers
# =====================================
MAX_RETRIES = 2


def _has_valid_gps(state: PotholeState) -> bool:
    lat = state.get("latitude")
    lon = state.get("longitude")
    if lat is None or lon is None:
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def route_after_detection(state: PotholeState) -> str:
    if state.get("error"):
        return "handle_error"
    if not state.get("pothole_detected"):
        return END
    if not _has_valid_gps(state):
        return "handle_error"
    return "location_agent"


def route_after_location(state: PotholeState) -> str:
    if state.get("location_error"):
        if state.get("retry_count", 0) < MAX_RETRIES:
            return "location_agent"
        return "handle_error"
    if state.get("location_details") or state.get("location_search_result"):
        return "authority_agent"
    return "handle_error"


def route_after_authority(state: PotholeState) -> str:
    if state.get("authority_error"):
        if state.get("retry_count", 0) < MAX_RETRIES:
            return "authority_agent"
        return "handle_error"
    if state.get("authority_found"):
        return "mail_agent"
    return "handle_error"


def route_after_mail(state: PotholeState) -> str:
    if state.get("mail_error"):
        if state.get("retry_count", 0) < MAX_RETRIES:
            return "mail_agent"
        return "handle_error"
    if state.get("email_generated"):
        return "verify_email"
    return "handle_error"


def route_after_verification(state: PotholeState) -> str:
    if state.get("email_verified"):
        return "human_approval"
    return "handle_error"


def route_after_approval(state: PotholeState) -> str:
    if state.get("human_approved"):
        return "send_email"
    if state.get("approval_feedback"):
        return "mail_agent"
    return END


def route_after_send(state: PotholeState) -> str:
    if state.get("email_sent"):
        return END
    if state.get("error"):
        return "handle_error"
    if state.get("send_error") and state.get("retry_count", 0) < MAX_RETRIES:
        return "send_email"
    return "handle_error"


# =====================================
# Graph Builder
# =====================================
def build_workflow(checkpointer=None):
    builder = StateGraph(PotholeState)

    # Nodes
    builder.add_node("detect_pothole", detect_pothole)
    builder.add_node("location_agent", location_agent)
    builder.add_node("authority_agent", _authority_node)
    builder.add_node("mail_agent", mail_agent)
    builder.add_node("verify_email", verify_email)
    builder.add_node("human_approval", human_approval)
    builder.add_node("send_email", send_email)
    builder.add_node("handle_error", handle_error)

    # Entry & linear edges
    builder.add_edge(START, "detect_pothole")
    builder.add_edge("handle_error", END)

    # Conditional edges
    builder.add_conditional_edges(
        "detect_pothole",
        route_after_detection,
        {
            "location_agent": "location_agent",
            "handle_error": "handle_error",
            END: END,
        },
    )
    builder.add_conditional_edges(
        "location_agent",
        route_after_location,
        {
            "location_agent": "location_agent",
            "authority_agent": "authority_agent",
            "handle_error": "handle_error",
        },
    )
    builder.add_conditional_edges(
        "authority_agent",
        route_after_authority,
        {
            "authority_agent": "authority_agent",
            "mail_agent": "mail_agent",
            "handle_error": "handle_error",
        },
    )
    builder.add_conditional_edges(
        "mail_agent",
        route_after_mail,
        {
            "mail_agent": "mail_agent",
            "verify_email": "verify_email",
            "handle_error": "handle_error",
        },
    )
    builder.add_conditional_edges(
        "verify_email",
        route_after_verification,
        {
            "human_approval": "human_approval",
            "handle_error": "handle_error",
        },
    )
    builder.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "send_email": "send_email",
            "mail_agent": "mail_agent",
            END: END,
        },
    )
    builder.add_conditional_edges(
        "send_email",
        route_after_send,
        {
            END: END,
            "send_email": "send_email",
            "handle_error": "handle_error",
        },
    )

    return builder.compile(checkpointer=checkpointer or InMemorySaver())


workflow = build_workflow()






















# REFERENCE TEST VALUES: for local workflow testing only (replace with browser GPS + upload later)
TEST_VIDEO_PATH = r"D:\Smart-Pothole-Reporting\13834838_1920_1080_30fps.mp4"
TEST_LATITUDE = 28.6129332   # REFERENCE: India Gate, New Delhi (from clients/opencage_client.py)
TEST_LONGITUDE = 77.2294928  # REFERENCE: India Gate, New Delhi (from clients/opencage_client.py)


async def run_test_workflow() -> None:
    config = {"configurable": {"thread_id": "test-run-1"}}
    initial_state: PotholeState = {
        "video_path": TEST_VIDEO_PATH,
        "latitude": TEST_LATITUDE,
        "longitude": TEST_LONGITUDE,
        "conf_threshold": 0.25,  # REFERENCE
        "frame_step": 10,        # REFERENCE
    }

    result = await workflow.ainvoke(initial_state, config=config)

    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print("\n=== HUMAN APPROVAL REQUIRED ===")
        print(f"Authority: {payload.get('authority_name')}")
        print(f"To:        {payload.get('authority_email')}")
        print(f"Location:  {payload.get('location_details')}")
        print(f"Image:     {payload.get('annotated_image_path')}")
        print(f"Subject:   {payload.get('email_subject')}")
        print(f"Body:\n{payload.get('email_body')}\n")

        choice = input("Approve and send email? (y/n): ").strip().lower()
        if choice == "y":
            decision = {"approved": True, "feedback": ""}
        else:
            feedback = input("Edit feedback (leave blank to cancel): ").strip()
            decision = {"approved": False, "feedback": feedback}

        result = await workflow.ainvoke(Command(resume=decision), config=config)

    print("\n=== WORKFLOW RESULT ===")
    print(f"Pothole detected: {result.get('pothole_detected')}")
    print(f"Location:         {result.get('location_details')}")
    print(f"Authority:        {result.get('authority_name')} ({result.get('authority_email')})")
    print(f"Email verified:   {result.get('email_verified')}")
    print(f"Email sent:       {result.get('email_sent')} (id={result.get('email_message_id')})")
    if result.get("error"):
        print(f"Error [{result.get('error_node')}]: {result.get('error')}")


if __name__ == "__main__":
    asyncio.run(run_test_workflow())