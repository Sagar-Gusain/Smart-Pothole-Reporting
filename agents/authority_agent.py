
import os
import json
from typing import Any

from dotenv import load_dotenv
from fastmcp import Client
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1"
)

tavily_url = (
    f"{os.getenv('TAVILY_MCP_URL')}"
    f"?tavilyApiKey={os.getenv('TAVILY_API_KEY')}"
)


async def search_authority(location: str) -> dict:

    async with Client(tavily_url) as mcp:

        query = (
            f"official government road maintenance authority "
            f"contact email phone {location}"
        )

        result = await mcp.call_tool(
            "tavily_search",
            {
                "query": query,
                "max_results": 3,
                "search_depth": "basic",
                "topic": "general"
            }
        )

        search_results = []

        structured = result.structured_content or {}
        for item in structured.get("results", []):
            search_results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content", "")[:400]
            })

        if not search_results:
            return {}

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": """
You are a government road authority discovery agent.

Identify government offices responsible for road maintenance.

Rules:
1. Use only supplied search results.
2. Prioritize official government sources.
3. Never invent contact details.
4. Do not assume responsibility without evidence.
5. Include source URLs.
6. Mark official government sources as verified.
7. Mark third-party sources as unverified.

Return ONLY valid JSON:

{
    "authorities": [
        {
            "office_name": "",
            "responsibility": "",
            "email": "",
            "phone": "",
            "website": "",
            "verification_status": "",
            "source_url": ""
        }
    ]
}
"""
                },
                {
                    "role": "user",
                    "content": json.dumps(search_results)
                }
            ],
            max_tokens=10000
        )

        content = (response.choices[0].message.content or "").strip()
        if content.startswith("```"):
            lines = content.splitlines()
            if len(lines) >= 2 and lines[-1].strip() == "```":
                content = "\n".join(lines[1:-1]).strip()

        return json.loads(content)


def _select_authority(authorities: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Prefer verified authorities with a contact email, then any entry with an email."""
    with_email = [a for a in authorities if (a.get("email") or "").strip()]
    if not with_email:
        return None
    for item in with_email:
        if (item.get("verification_status") or "").strip().lower() == "verified":
            return item
    return with_email[0]


async def authority_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Find the government authority responsible for road maintenance."""

    location_raw = state.get("location_details") or state.get("location_search_result") or ""
    retry_count = state.get("retry_count", 0)

    if isinstance(location_raw, dict):
        location = (location_raw.get("formatted_address") or "").strip()
    else:
        location = str(location_raw).strip()

    if not location:
        return {
            "authority_found": False,
            "authority_error": "Location details not available.",
            "retry_count": retry_count + 1,
        }

    try:
        result = await search_authority(location)

        authorities = result.get("authorities", [])
        authority = _select_authority(authorities)

        if not authority:
            return {
                "authority_found": False,
                "authority_error": "No authority with a contact email was found.",
                "retry_count": retry_count + 1,
            }

        return {
            "authority_name": authority.get("office_name", ""),
            "authority_type": authority.get("responsibility", ""),
            "authority_address": "",
            "authority_email": (authority.get("email") or "").strip(),
            "authority_website": authority.get("website", ""),
            "authority_source": authority.get("source_url", ""),
            "authority_found": True,
            "authority_error": "",
            "retry_count": 0,
        }

    except Exception as e:
        return {
            "authority_found": False,
            "authority_error": str(e),
            "retry_count": retry_count + 1,
        }
