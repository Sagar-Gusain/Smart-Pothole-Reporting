
import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)


def mail_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Generate a professional pothole complaint email."""
    retry_count = state.get("retry_count", 0)

    try:
        location = state.get("location_details") or state.get("location_search_result") or ""
        if isinstance(location, dict):
            location = location.get("formatted_address") or str(location)

        authority_name = state.get("authority_name", "")
        authority_email = state.get("verified_email") or state.get("authority_email", "")

        latitude = state.get("latitude")
        longitude = state.get("longitude")
        coordinates = (
            f"{latitude}, {longitude}"
            if latitude is not None and longitude is not None
            else "Not available"
        )

        pothole_count = state.get("pothole_count", 0)
        max_confidence = state.get("max_confidence", 0.0)
        annotated_image_path = state.get("annotated_image_path", "")
        detection_details = (
            f"Detected potholes: {pothole_count}, "
            f"Max confidence: {max_confidence}, "
            f"Annotated image: {annotated_image_path or 'Not available'}"
        )

        approval_feedback = state.get("approval_feedback", "")
        verification_error = state.get("verification_error", "")

        if not authority_email:
            return {
                "email_generated": False,
                "mail_error": "Authority email is missing.",
                "retry_count": retry_count + 1,
            }

        prompt = f"""
You are a professional government grievance email writer.

Draft a formal complaint email regarding a detected pothole.

POTHOLE DETAILS:
Location: {location}
Coordinates: {coordinates}
Detection Details: {detection_details}

AUTHORITY DETAILS:
Name: {authority_name}
Email: {authority_email}

PREVIOUS FEEDBACK:
Approval Feedback: {approval_feedback}
Verification Error: {verification_error}

Instructions:
1. Write a concise and professional complaint.
2. Clearly mention the pothole location.
3. Request inspection and necessary road repairs.
4. Do not invent missing information.
5. Use a respectful and formal tone.
6. If feedback or verification errors exist, correct the previous draft accordingly.

Return in this exact format:

SUBJECT:
[Email subject]

BODY:
[Email body]
"""

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=800
        )

        content = (response.choices[0].message.content or "").strip()

        if "BODY:" not in content:
            raise ValueError("LLM response missing 'BODY:' section.")

        subject, body = content.split("BODY:", 1)

        email_subject = subject.replace("SUBJECT:", "").strip()
        email_body = body.strip()

        if not email_subject or not email_body:
            raise ValueError("Incomplete email generated.")

        return {
            "email_subject": email_subject,
            "email_body": email_body,
            "email_generated": True,
            "mail_error": "",
            "approval_feedback": "",
            "retry_count": 0,
        }

    except Exception as e:
        return {
            "email_generated": False,
            "mail_error": str(e),
            "retry_count": retry_count + 1,
        }
