
"""Local OpenCage MCP client."""

import asyncio
from fastmcp import Client

MCP_SERVER_URL = "http://127.0.0.1:8000/mcp"


async def main():

    async with Client(MCP_SERVER_URL) as client:

        print("Connected to Local OpenCage MCP Server!")

        tools = await client.list_tools()

        print("\nAvailable tools:")

        for tool in tools:
            print(f"- {tool.name}: {tool.description}")

        result = await client.call_tool(
            "geocode_location",
            {
                "place": "India Gate, New Delhi, India"
            }
        )

        print("\nGeocoding Result:")
        print(result.data)

        reverse_result = await client.call_tool(
            "reverse_geocode",
            {
                "latitude": 28.6129332,
                "longitude": 77.2294928
            }
        )

        print("\nReverse Geocoding Result:")
        print(reverse_result.data)


if __name__ == "__main__":
    asyncio.run(main())
