FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastmcp httpx python-dotenv
COPY mcp_servers ./mcp_servers
ENV PYTHONUNBUFFERED=1
CMD ["python", "mcp_servers/opencage_server.py"]
