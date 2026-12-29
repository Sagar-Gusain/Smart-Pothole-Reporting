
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

    try:
        location = state.get("location_details", "")
        authority_name = state.get("authority_name", "")
        authority_email = state.get("authority_email", "")

        coordinates = state.get("coordinates", "")
        detection_details = state.get("detection_details", "")

        approval_feedback = state.get("approval_feedback", "")
        verification_error = state.get("verification_error", "")

        if not authority_email:
            return {
                "email_generated": False,
                "mail_error": "Authority email is missing."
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

        content = response.choices[0].message.content.strip()

        subject, body = content.split("BODY:", 1)

        email_subject = subject.replace("SUBJECT:", "").strip()
        email_body = body.strip()

        if not email_subject or not email_body:
            raise ValueError("Incomplete email generated.")

        return {
            "email_subject": email_subject,
            "email_body": email_body,
            "email_generated": True,
            "mail_error": ""
        }

    except Exception as e:
        return {
            "email_generated": False,
            "mail_error": str(e)
        }
