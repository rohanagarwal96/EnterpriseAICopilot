from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_issue, get_recent_issues, list_open_issues, search_jira

app = FastAPI(title="MCP Jira Server")

TOOL_REGISTRY = {
    "search_jira": search_jira,
    "get_issue": get_issue,
    "list_open_issues": list_open_issues,
    "get_recent_issues": get_recent_issues,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_jira",
        "description": "Full-text JQL search across the Jira SCRUM project",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_issue",
        "description": "Retrieve full Jira issue details by key (e.g. SCRUM-42)",
        "input_schema": {
            "type": "object",
            "properties": {"issue_key": {"type": "string"}},
            "required": ["issue_key"],
        },
    },
    {
        "name": "list_open_issues",
        "description": "List open Jira issues, optionally filtered by label",
        "input_schema": {
            "type": "object",
            "properties": {"label": {"type": "string", "default": ""}},
            "required": [],
        },
    },
    {
        "name": "get_recent_issues",
        "description": "List Jira issues updated in the last N days",
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "default": 7}},
            "required": [],
        },
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-jira"}


@app.get("/tools")
async def tools() -> list:
    return TOOL_DEFINITIONS


@app.post("/invoke")
async def invoke(req: InvokeRequest, _: dict = Depends(verify_token)) -> dict:
    fn = TOOL_REGISTRY.get(req.tool)
    if fn is None:
        raise HTTPException(status_code=400, detail=f"Unknown tool: {req.tool!r}")
    try:
        output = await fn(**req.input)
    except TypeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input for {req.tool!r}: {exc}")
    return {"output": output}
