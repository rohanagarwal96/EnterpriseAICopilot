# SPEC-14: Automated Documentation Generation

## Goal
Implement the documentation generation feature — given a function, class, or
module, the copilot produces a structured docstring or Markdown documentation
page. Exposes this through `/api/docs/generate` and `mode: "docs"` on the chat
endpoint.

## Dependencies
- SPEC-08 (agent core)
- SPEC-09 (RAG retriever)
- SPEC-10 (codebase MCP — `get_file` tool used here)
- SPEC-16, 17, 18 (auth)

## Scope
- `POST /api/docs/generate` — dedicated endpoint for doc generation
- Doc generation prompt template
- Support for three output formats: `docstring`, `markdown`, `confluence`
- Auto-fetch source code via `get_file` MCP tool when `file_path` is provided
- Quality check: generated docs are verified to reference real identifiers from the source

## Out of Scope
- Writing generated docs back to Confluence (future feature)
- Code suggestion (SPEC-13)
- NL querying (SPEC-15)

## Acceptance Criteria
1. `POST /api/docs/generate` with `{"file_path": "src/paperless/consumer.py", "symbol": "DocumentConsumer", "format": "docstring"}` returns a valid Python docstring
2. `format: "markdown"` returns a structured Markdown page with sections
3. `format: "confluence"` returns Confluence storage format HTML
4. Generated docs reference the actual method names, parameters, and return types from the source
5. `POST /api/docs/generate` without auth returns 401
6. `pytest tests/unit/test_doc_generation.py -v` passes

## Technical Design

### DocGenerationRequest model
```python
class DocGenerationRequest(BaseModel):
    file_path: str | None = None         # relative path in paperless-ngx repo
    symbol: str | None = None            # function or class name to document
    source_code: str | None = None       # direct source input (alternative to file_path)
    format: Literal["docstring", "markdown", "confluence"] = "docstring"
    session_id: str
```
Either `file_path` + `symbol` or `source_code` must be provided.

### Doc Generation Prompt
```
You are a technical documentation writer. Generate {format} documentation for
the provided code.

Rules:
- Document every parameter with its type and purpose
- Document return values and raised exceptions
- Include a brief usage example for non-trivial functions
- Reference related functions/classes found in the codebase (use search_codebase if needed)
- Be precise and concise — avoid padding

Output ONLY the documentation, no explanation or preamble.
```

### Agent Flow
```
1. If file_path provided → call get_file(file_path) to fetch source
2. If symbol provided → extract the specific function/class from source
3. Optionally call search_codebase to find related code (callers, dependencies)
4. Generate documentation in requested format
5. Return formatted output
```

### Format Transformations
- `docstring`: Output wrapped in triple-quotes, follows Google docstring style
- `markdown`: Structured page with `## Parameters`, `## Returns`, `## Example` sections
- `confluence`: Markdown converted to Confluence storage format using the same
  converter from SPEC-06

### Endpoint
```python
@router.post("/docs/generate")
async def generate_docs(
    request: DocGenerationRequest,
    user: UserContext = CurrentUser,
):
    # Validate: must have file_path or source_code
    if not request.file_path and not request.source_code:
        raise HTTPException(400, "Provide file_path or source_code")

    agent = build_agent(
        session_id=request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="docs",
    )
    # Build structured prompt from request fields
    prompt = build_doc_prompt(request)
    result = await agent.ainvoke({"messages": [HumanMessage(prompt)]}, ...)
    return {"documentation": extract_final_response(result)}
```

## Test Plan

`tests/unit/test_doc_generation.py`:
- Assert missing `file_path` and `source_code` returns 400
- Assert `build_doc_prompt` produces correct prompt for each format
- Assert docstring format output is wrapped in triple-quotes
- Assert markdown format contains expected section headers

`tests/integration/test_doc_generation_e2e.py`:
- Generate docstring for a known paperless-ngx function
- Assert output references correct parameter names from actual source
- Mark `@pytest.mark.integration`

## Files Created / Modified
```
backend/
├── app/
│   ├── agent/
│   │   └── prompts.py       (updated — DOC_GENERATION_PROMPT added)
│   └── api/
│       └── routes/
│           └── docs_gen.py  (updated — replaces 501 stub)
└── tests/
    ├── unit/
    │   └── test_doc_generation.py      (new)
    └── integration/
        └── test_doc_generation_e2e.py  (new)
```
