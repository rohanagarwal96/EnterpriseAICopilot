from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_page, get_page_by_title, list_space_pages, search_confluence

app = FastAPI(title="MCP Confluence Server")

TOOL_REGISTRY = {
    "search_confluence": search_confluence,
    "get_page": get_page,
    "get_page_by_title": get_page_by_title,
    "list_space_pages": list_space_pages,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_confluence",
        "description": "Full-text search across the Confluence SCRUM space",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_page",
        "description": "Retrieve full Confluence page content by page ID",
        "input_schema": {
            "type": "object",
            "properties": {"page_id": {"type": "string"}},
            "required": ["page_id"],
        },
    },
    {
        "name": "get_page_by_title",
        "description": "Find and return a Confluence page by title",
        "input_schema": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
    {
        "name": "list_space_pages",
        "description": "List top-level pages in the Confluence SCRUM space",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-confluence"}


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
