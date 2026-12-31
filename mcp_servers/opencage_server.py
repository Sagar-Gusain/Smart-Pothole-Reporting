
import os
import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("OpenCage Geocoding Server")

OPENCAGE_API_KEY = os.getenv("OPENCAGE_API_KEY")

OPENCAGE_URL = "https://api.opencagedata.com/geocode/v1/json"


def _require_api_key() -> str:
    api_key = (OPENCAGE_API_KEY or "").strip()
    if not api_key:
        raise ValueError("OPENCAGE_API_KEY is missing. Add it to your .env file.")
    return api_key


@mcp.tool
async def geocode_location(place: str) -> dict:
    """Convert a place name or address into geographic coordinates."""

    api_key = _require_api_key()
    async with httpx.AsyncClient() as client:

        response = await client.get(
            OPENCAGE_URL,
            params={
                "q": place,
                "key": api_key,
                "limit": 1
            }
        )

        response.raise_for_status()
        data = response.json()

        if not data["results"]:
            return {"error": "Location not found"}

        result = data["results"][0]

        return {
            "formatted_address": result["formatted"],
            "latitude": result["geometry"]["lat"],
            "longitude": result["geometry"]["lng"]
        }


@mcp.tool
async def reverse_geocode(
    latitude: float,
    longitude: float
) -> dict:
    """Convert geographic coordinates into a readable address."""

    api_key = _require_api_key()
    async with httpx.AsyncClient() as client:

        response = await client.get(
            OPENCAGE_URL,
            params={
                "q": f"{latitude},{longitude}",
                "key": api_key,
                "limit": 1
            }
        )

        response.raise_for_status()
        data = response.json()

        if not data["results"]:
            return {"error": "Address not found"}

        return {
            "formatted_address": data["results"][0]["formatted"]
        }


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000"))
    )

