
import os
import asyncio
from dotenv import load_dotenv
from fastmcp import Client

load_dotenv()

API_KEY = os.getenv("TAVILY_API_KEY")

URL = f"https://mcp.tavily.com/mcp/?tavilyApiKey={API_KEY}"

client = Client(URL)


async def main():
    async with client:
        tools = await client.list_tools()

        print("Available Tavily tools:\n")

        for tool in tools:
            print(f"Tool: {tool.name}")
            print(f"Description: {tool.description}")
            print(f"Schema: {tool.inputSchema}")
            print("-" * 60)


if __name__ == "__main__":
    asyncio.run(main())
