from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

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
def human_approval(state: PotholeState) -> dict:
    """Pause with LangGraph interrupt() and populate approval_required, human_approved, and approval_feedback."""
    return {}


def handle_error(state: PotholeState) -> dict:
    """Record error, error_node, and terminal status for caller response."""
    return {}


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
    if state.get("verification_error") and state.get("retry_count", 0) < MAX_RETRIES:
        return "mail_agent"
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
    if state.get("send_error") and state.get("retry_count", 0) < MAX_RETRIES:
        return "send_email"
    return "handle_error"


# =====================================
# Graph Builder
# =====================================
def build_workflow():
    builder = StateGraph(PotholeState)

    # Nodes
    builder.add_node("detect_pothole", detect_pothole)
    builder.add_node("location_agent", location_agent)
    builder.add_node("authority_agent", authority_agent)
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
            "mail_agent": "mail_agent",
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

    return builder.compile()


workflow = build_workflow()

if __name__ == "__main__":

    graph = build_workflow()

    # Generate workflow diagram
    png_data = graph.get_graph().draw_mermaid_png()

    # Save as image
    with open("workflow.png", "wb") as f:
        f.write(png_data)

    print("Workflow diagram generated successfully!")