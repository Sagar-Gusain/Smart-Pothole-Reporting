
"""Standalone test: Groq AI email drafting + Gmail MCP with human approval."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.client.elicitation import ElicitResult
from openai import OpenAI

from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GMAIL_MCP_URL = "https://gmailmcp.googleapis.com/mcp/v1"
TEST_RECIPIENT = "sagargusai2007@gmail.com"

TOKEN_FILE = BASE_DIR / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send"
]


def get_gmail_access_token() -> str:
    """Authenticate using OAuth and refresh expired access tokens."""

    credentials = None

    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES
        )

    if credentials and credentials.expired and credentials.refresh_token:
        print("Refreshing Gmail access token...")
        credentials.refresh(Request())

    if not credentials or not credentials.valid:

        client_id = os.getenv("GOOGLE_CLIENT_ID")
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        token_uri = os.getenv(
            "GOOGLE_TOKEN_URI",
            "https://oauth2.googleapis.com/token"
        )

        if not client_id or not client_secret:
            raise ValueError("Google OAuth credentials missing from .env")

        client_config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "token_uri": token_uri,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "redirect_uris": ["http://localhost"]
            }
        }

        print("Opening Google OAuth login...")

        flow = InstalledAppFlow.from_client_config(
            client_config,
            SCOPES
        )

        credentials = flow.run_local_server(port=0)

    TOKEN_FILE.write_text(
        credentials.to_json(),
        encoding="utf-8"
    )

    print("Gmail OAuth authentication successful!")

    return credentials.token


def generate_test_email() -> tuple[str, str]:
    """Generate test email using Groq."""

    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not groq_api_key:
        raise ValueError("GROQ_API_KEY is missing.")

    llm = OpenAI(
        api_key=groq_api_key,
        base_url="https://api.groq.com/openai/v1",
    )

    response = llm.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "user",
                "content": (
                    "Write a short test email for a Smart Pothole Reporting "
                    "System to verify AI email generation and Gmail delivery.\n\n"
                    "Return in this exact format:\n"
                    "SUBJECT:\n[Email subject]\n\n"
                    "BODY:\n[Plain-text email body]"
                ),
            }
        ],
        max_tokens=400,
    )

    content = (response.choices[0].message.content or "").strip()

    if "BODY:" not in content:
        raise ValueError(f"Unexpected LLM format:\n{content}")

    subject_part, body_part = content.split("BODY:", 1)

    subject = subject_part.replace("SUBJECT:", "").strip()
    body = body_part.strip()

    if not subject or not body:
        raise ValueError("AI returned an empty subject or body.")

    return subject, body


async def elicitation_handler(
    message,
    response_type,
    params,
    context
):
    """Handle Gmail MCP approval requests through terminal input."""

    print("\n" + "=" * 55)
    print("GMAIL MCP - HUMAN APPROVAL REQUIRED")
    print("=" * 55)

    print(f"\nServer message:\n{message}")

    schema = getattr(params, "requested_schema", None)

    if not response_type or not schema:
        print("\nCannot identify the approval form.")
        print("Declining the request for safety.")
        return ElicitResult(action="decline")

    properties = schema.get("properties", {})

    if not properties:
        print("\nApproval form contains no fields.")
        return ElicitResult(action="decline")

    answers = {}

    for field_name, field_info in properties.items():

        print(f"\n{field_name}:")
        
        description = field_info.get("description")

        if description:
            print(description)

        enum_values = field_info.get("enum", [])
        field_type = field_info.get("type")

        if enum_values:
            print("\nAvailable choices:")

            for index, choice in enumerate(enum_values, 1):
                print(f"{index}. {choice}")

            choice = input("\nSelect an option: ").strip()

            if choice.isdigit():
                index = int(choice) - 1

                if 0 <= index < len(enum_values):
                    answers[field_name] = enum_values[index]
                    continue

            if choice in enum_values:
                answers[field_name] = choice
                continue

            print("Invalid choice. Declining approval.")
            return ElicitResult(action="decline")

        elif field_type == "boolean":
            choice = input("Approve? (y/n): ").strip().lower()

            if choice not in ("y", "yes", "n", "no"):
                print("Invalid response. Declining approval.")
                return ElicitResult(action="decline")

            answers[field_name] = choice in ("y", "yes")

        elif field_type == "string":
            answers[field_name] = input("Enter response: ").strip()

        elif field_type in ("integer", "number"):
            choice = input("Enter number: ").strip()

            try:
                answers[field_name] = (
                    int(choice) if field_type == "integer"
                    else float(choice)
                )
            except ValueError:
                print("Invalid number. Declining approval.")
                return ElicitResult(action="decline")

        else:
            print(f"Unsupported approval field: {field_name}")
            return ElicitResult(action="decline")

    confirm = input(
        "\nSubmit these approval details? (y/n): "
    ).strip().lower()

    if confirm not in ("y", "yes"):
        print("Approval declined.")
        return ElicitResult(action="decline")

    print("\nSubmitting approval to Gmail MCP...")

    return ElicitResult(
        action="accept",
        content=response_type(**answers)
    )


async def main() -> None:

    print("1. Testing AI email generation (Groq)...")

    subject, body = generate_test_email()

    print("\n--- AI Draft ---")
    print(f"To:      {TEST_RECIPIENT}")
    print(f"Subject: {subject}")
    print(f"Body:\n{body}")
    print("----------------\n")

    print("2. Authenticating Gmail using OAuth...")

    access_token = get_gmail_access_token()

    confirm = input(
        f"\nSend this test email to {TEST_RECIPIENT}? (y/n): "
    ).strip().lower()

    if confirm != "y":
        print("Cancelled. No email sent.")
        return

    print("\n3. Connecting to Gmail MCP...")

    transport = StreamableHttpTransport(
        url=GMAIL_MCP_URL,
        headers={
            "Authorization": f"Bearer {access_token}"
        },
    )

    async with Client(
        transport,
        elicitation_handler=elicitation_handler
    ) as client:

        tools = await client.list_tools()

        print("Available Gmail MCP tools:")

        for tool in tools:
            print(f"- {tool.name}")

        print(f"\n4. Sending test email to {TEST_RECIPIENT}...")

        result = await client.call_tool(
            "send_message",
            {
                "to": [TEST_RECIPIENT],
                "subject": subject,
                "body": body,
            },
        )

        print("\nGmail MCP Response:")
        print(result.data if result.data is not None else result)


if __name__ == "__main__":
    asyncio.run(main())
