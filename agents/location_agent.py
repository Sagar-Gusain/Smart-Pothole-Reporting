
from typing import Any
from fastmcp import Client


import os

MCP_SERVER_URL = os.getenv(
    "OPENCAGE_MCP_URL",
    "http://127.0.0.1:8000/mcp"
)


async def location_agent(state: dict[str, Any]) -> dict[str, Any]:
    """Use OpenCage MCP to convert coordinates into a readable address."""

    latitude = state.get("latitude")
    longitude = state.get("longitude")
    retry_count = state.get("retry_count", 0)

    if latitude is None or longitude is None:
        return {
            "location_error": "Latitude or longitude is missing.",
            "retry_count": retry_count + 1,
        }

    try:
        async with Client(MCP_SERVER_URL) as client:

            result = await client.call_tool(
                "reverse_geocode",
                {
                    "latitude": latitude,
                    "longitude": longitude
                }
            )

            location_details = result.data

            if not location_details or (
                isinstance(location_details, dict) and location_details.get("error")
            ):
                err = (
                    location_details.get("error")
                    if isinstance(location_details, dict)
                    else "Empty location response."
                )
                return {
                    "location_details": {},
                    "location_error": err,
                    "retry_count": retry_count + 1,
                }

            return {
                "location_details": location_details,
                "location_error": "",
                "retry_count": 0,
            }

    except Exception as e:
        return {
            "location_error": str(e),
            "retry_count": retry_count + 1,
        }
