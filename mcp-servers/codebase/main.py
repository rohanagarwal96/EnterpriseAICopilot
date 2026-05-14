from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from auth import verify_token
from tools import get_file, get_symbol, list_directory, search_codebase

app = FastAPI(title="MCP Codebase Server")

TOOL_REGISTRY = {
    "search_codebase": search_codebase,
    "get_file": get_file,
    "list_directory": list_directory,
    "get_symbol": get_symbol,
}

TOOL_DEFINITIONS = [
    {
        "name": "search_codebase",
        "description": "Semantic search over the paperless-ngx codebase using embeddings",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Natural language search query"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_file",
        "description": "Retrieve the full content of a source file by relative path",
        "input_schema": {
            "type": "object",
            "properties": {"file_path": {"type": "string", "description": "Relative path from repo root"}},
            "required": ["file_path"],
        },
    },
    {
        "name": "list_directory",
        "description": "List files and subdirectories at the given relative path",
        "input_schema": {
            "type": "object",
            "properties": {"directory_path": {"type": "string", "description": "Relative path from repo root"}},
            "required": ["directory_path"],
        },
    },
    {
        "name": "get_symbol",
        "description": "Look up a function or class by name in the codebase",
        "input_schema": {
            "type": "object",
            "properties": {"symbol_name": {"type": "string", "description": "Function or class name"}},
            "required": ["symbol_name"],
        },
    },
]


class InvokeRequest(BaseModel):
    tool: str
    input: dict


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "mcp-codebase"}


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
