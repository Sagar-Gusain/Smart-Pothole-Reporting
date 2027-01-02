Smart Pothole Reporting (IN PROGRESS)🚧
# Smart Pothole Reporting

An AI-powered, multi-agent pothole detection and reporting system that combines computer vision, location intelligence, and automated email generation to simplify road damage reporting.

<p align="center">   <a href="https://streamlit-frontend-production-ddff6375.up.railway.app">     <strong>🚀 Live Demo</strong>   </a> </p>

## Overview

Smart Pothole Reporting aims to automate pothole reporting by combining computer vision, location intelligence, web search, and AI-powered email generation.

The system detects potholes from images, identifies the relevant authorities based on geographical location, generates structured complaint emails, and sends them through Gmail MCP after human approval.

## Workflow

1. **Pothole Detection:** YOLO11n-seg detects and segments potholes from captured images.
2. **Location Agent:** Retrieves geographical coordinates and location details using Google Maps MCP tools.
3. **Authority Agent:** Uses Tavily search and Groq LLM to identify relevant authorities and their official contact information.
4. **Email Agent:** Generates structured complaint emails using Groq.
5. **Email Verification:** Verifies generated email details before submission.
6. **Human Approval:** Requests explicit user confirmation before sending an email.
7. **Email Submission:** Uses Gmail MCP to send approved complaint emails.

## Architecture

The application uses **LangGraph** to orchestrate specialized agents and manage the reporting workflow.

Each agent handles a specific responsibility, while MCP integrations provide access to external tools and services.

### Workflow Diagram

![Smart Pothole Reporting Workflow](workflow.png)

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Object Detection | YOLO11n-seg |
| Computer Vision | OpenCV |
| LLM | Groq (GPT-OSS 120B) |
| Agent Orchestration | LangGraph |
| MCP Integration | FastMCP |
| Web Search | Tavily |
| Location Services | Google Maps MCP |
| Email Integration | Gmail MCP |
| Monitoring & Observability | MLflow |

## Project Structure

```text
Smart-Pothole-Reporting/
│
├── agents/
│   ├── authority_agent.py
│   ├── location_agent.py
│   ├── mail_agent.py
│   ├── send_email.py
│   └── verify_email.py
│
├── clients/
│   └── gmail_mcp_client.py
│
├── graph/
│   └── workflow.py
│
├── workflow.png
├── requirements.txt
├── .env
├── .gitignore
└── README.md
```
