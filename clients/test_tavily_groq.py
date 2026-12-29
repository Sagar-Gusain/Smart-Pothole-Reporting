import os
import asyncio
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


async def main():

    async with Client(tavily_url) as mcp:

        print("Searching with Tavily...")

        result = await mcp.call_tool(
            "tavily_search",
            {
                "query": "official Uttarakhand PWD Dehradun road maintenance contact email",
                "max_results": 3,
                "search_depth": "basic",
                "topic": "general"
            }
        )

        print("Tavily response received.")

        search_results = []

        for item in result.structured_content.get("results", []):
            search_results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content", "")[:400]
            })

        print("Number of results:", len(search_results))
        print("Sending results to Groq...")

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": """
You are a government road authority discovery agent.

Identify government offices responsible for road maintenance
using the supplied Tavily search results.

Rules:
1. Use only information present in search results.
2. Prioritize official government websites.
3. Never invent contact details.
4. Preserve exact office names and email addresses.
5. Do not assume responsibility without supporting evidence.
6. Include source URLs.
7. Official government sources = verified.
8. Third-party sources = unverified.

Return ONLY valid JSON:

{
    "location": "",
    "authorities": [
        {
            "office_name": "",
            "responsibility": "",
            "email": "",
            "phone": "",
            "verification_status": "",
            "source_url": ""
        }
    ],
    "message": ""
}
"""
                },
                {
                    "role": "user",
                    "content": str(search_results)
                }
            ],
            max_tokens=6000
        )

        print("\nAuthority Agent Response:")
        print(response.choices[0].message.content)


if __name__ == "__main__":
    asyncio.run(main())