"""Google Maps MCP client wrapper (minimal stub)."""


class GoogleMapsClient:
    """Connects to Google Maps MCP server using server-side credentials from .env."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key
