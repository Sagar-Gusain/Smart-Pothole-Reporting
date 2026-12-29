import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GMAIL_MCP_URL = "https://gmailmcp.googleapis.com/mcp/v1"
TOKEN_FILE = BASE_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def _get_gmail_access_token() -> str:
    """Load OAuth credentials from token.json and refresh when expired.

    Falls back to GMAIL_ACCESS_TOKEN from .env if token.json is not present.
    Never opens an interactive browser login inside the workflow node.
    """
    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")

        if credentials.valid and credentials.token:
            return credentials.token

        raise ValueError(
            "token.json is invalid or expired without a refresh token. "
            "Re-authenticate using clients/gmail_mcp_client.py."
        )

    env_token = os.getenv("GMAIL_ACCESS_TOKEN", "").strip()
    if env_token:
        return env_token

    raise ValueError(
        "Gmail credentials not found (neither token.json nor GMAIL_ACCESS_TOKEN). "
        "Run clients/gmail_mcp_client.py once to generate token.json."
    )


def _extract_message_id(result: Any) -> str:
    for candidate in (
        getattr(result, "data", None),
        getattr(result, "structured_content", None),
        getattr(result, "structuredContent", None),
    ):
        if isinstance(candidate, dict):
            msg_id = candidate.get("id") or candidate.get("messageId")
            if msg_id:
                return str(msg_id)

    for block in getattr(result, "content", None) or []:
        text = getattr(block, "text", None)
        if not text:
            continue
        try:
            payload = json.loads(text)
            if isinstance(payload, dict):
                msg_id = payload.get("id") or payload.get("messageId")
                if msg_id:
                    return str(msg_id)
        except json.JSONDecodeError:
            continue

    return ""


async def _elicitation_handler(message, response_type, params, context):
    """Handle Gmail MCP elicitation after LangGraph human_approval already approved sending.

    Auto-answers unambiguous confirmation fields; prompts in terminal if interactive;
    otherwise declines for safety.
    """
    schema = getattr(params, "requested_schema", None)
    if not response_type or not schema:
        return ElicitResult(action="decline")

    properties = schema.get("properties", {})
    if not properties:
        return ElicitResult(action="decline")

    approve_words = {"approve", "approved", "confirm", "confirmed", "send", "yes", "accept"}
    answers: dict[str, Any] = {}

    for field_name, field_info in properties.items():
        field_type = field_info.get("type")
        enum_values = field_info.get("enum", [])

        if field_type == "boolean":
            answers[field_name] = True
            continue

        if enum_values:
            matched = next(
                (v for v in enum_values if str(v).strip().lower() in approve_words),
                None,
            )
            if matched is not None:
                answers[field_name] = matched
                continue

        if not sys.stdin.isatty():
            return ElicitResult(action="decline")

        print(f"\nGmail MCP approval requested: {message}")
        if enum_values:
            for idx, choice in enumerate(enum_values, 1):
                print(f"  {idx}. {choice}")
            raw = input(f"{field_name} (choose option): ").strip()
            if raw.isdigit() and 1 <= int(raw) <= len(enum_values):
                answers[field_name] = enum_values[int(raw) - 1]
            elif raw in enum_values:
                answers[field_name] = raw
            else:
                return ElicitResult(action="decline")
        elif field_type == "string":
            answers[field_name] = input(f"{field_name}: ").strip()
        elif field_type == "integer":
            try:
                answers[field_name] = int(input(f"{field_name}: ").strip())
            except ValueError:
                return ElicitResult(action="decline")
        elif field_type == "number":
            try:
                answers[field_name] = float(input(f"{field_name}: ").strip())
            except ValueError:
                return ElicitResult(action="decline")
        else:
            return ElicitResult(action="decline")

    return ElicitResult(action="accept", content=response_type(**answers))


async def _send_via_gmail_mcp(
    access_token: str,
    recipient: str,
    subject: str,
    body: str,
) -> tuple[bool, str, str]:
    transport = StreamableHttpTransport(
        url=GMAIL_MCP_URL,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    async with Client(
        transport,
        elicitation_handler=_elicitation_handler,
    ) as client:
        result = await client.call_tool(
            "send_message",
            {
                "to": [recipient],
                "subject": subject,
                "body": body,
            },
        )

        if getattr(result, "is_error", False) or getattr(result, "isError", False):
            error_parts = [
                getattr(b, "text", "")
                for b in (getattr(result, "content", None) or [])
            ]
            err_msg = " ".join(p for p in error_parts if p).strip()
            return False, "", err_msg or "Gmail MCP returned an error."

        return True, _extract_message_id(result), ""


async def send_email(state: dict[str, Any]) -> dict[str, Any]:
    """Send approved email via Gmail MCP and populate email_sent, email_message_id, or send_error."""
    retry_count = state.get("retry_count", 0)

    if not state.get("human_approved"):
        msg = "Email cannot be sent without explicit human approval."
        return {
            "email_sent": False,
            "email_message_id": "",
            "send_error": msg,
            "error": msg,
            "error_node": "send_email",
        }

    recipient = (state.get("verified_email") or state.get("authority_email") or "").strip()
    subject = (state.get("email_subject") or "").strip()
    body = (state.get("email_body") or "").strip()

    if not recipient or not subject or not body:
        msg = "Missing recipient, subject, or body for email submission."
        return {
            "email_sent": False,
            "email_message_id": "",
            "send_error": msg,
            "error": msg,
            "error_node": "send_email",
        }

    try:
        access_token = _get_gmail_access_token()
    except Exception as e:
        msg = str(e)
        return {
            "email_sent": False,
            "email_message_id": "",
            "send_error": msg,
            "error": msg,
            "error_node": "send_email",
        }

    try:
        sent, message_id, err_msg = await _send_via_gmail_mcp(
            access_token=access_token,
            recipient=recipient,
            subject=subject,
            body=body,
        )

        if not sent:
            return {
                "email_sent": False,
                "email_message_id": "",
                "send_error": err_msg,
                "retry_count": retry_count + 1,
            }

        return {
            "email_sent": True,
            "email_message_id": message_id,
            "send_error": "",
            "error": "",
            "error_node": "",
            "retry_count": 0,
        }

    except Exception as e:
        return {
            "email_sent": False,
            "email_message_id": "",
            "send_error": str(e),
            "retry_count": retry_count + 1,
        }
