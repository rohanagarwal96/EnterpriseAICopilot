# SPEC-08: LangChain Agent Core

## Goal
Build the central LangChain ReAct agent that powers all three copilot features.
This spec wires the LLM, tool registration, conversation memory, streaming
response, and the FastAPI endpoint that CopilotKit talks to. Feature-specific
tools are registered here as stubs and filled in by SPEC-13–15.

## Dependencies
- SPEC-03 (Azure OpenAI integration)
- SPEC-07 (FastAPI scaffold — replaces the `/api/chat` stub)

## Scope
- `backend/app/agent/core.py` — LangChain ReAct agent using LangGraph
- `backend/app/agent/tools.py` — tool registry (stubs for MCP tools, real system prompt tools)
- `backend/app/agent/memory.py` — per-session conversation memory using Redis
- `backend/app/agent/prompts.py` — system prompt template
- `POST /api/chat` route implementation with streaming Server-Sent Events (SSE)
- Request/response Pydantic models for the chat endpoint
- Proper propagation of `user_token` and `session_id` through the agent call stack

## Out of Scope
- MCP tool implementations (SPEC-10–12)
- RAG retrieval (SPEC-09 provides the retriever, wired in SPEC-13)
- Authentication (SPEC-16 — the route accepts requests without auth at this stage)
- Audit logging callback (SPEC-19)

## Acceptance Criteria
1. `POST /api/chat` with `{"message": "hello", "session_id": "test-123"}` returns a streamed SSE response
2. The agent correctly uses conversation history — a follow-up "what did I just ask?" returns the prior question
3. Conversation history persists in Redis and survives a backend restart
4. A new `session_id` starts a fresh conversation with no prior context
5. The agent gracefully handles tool errors without crashing — returns an error message to the user
6. Streaming tokens appear incrementally (not all at once) when tested via `curl --no-buffer`
7. `pytest tests/unit/test_agent.py -v` passes with mocked LLM and tools

## Technical Design

### Agent Architecture
Use LangGraph's `create_react_agent` for the agent loop. This gives structured
tool-use with automatic retry on malformed tool calls.

```python
from langgraph.prebuilt import create_react_agent
from app.llm import get_llm
from app.agent.tools import get_tools
from app.agent.memory import get_memory

def build_agent(session_id: str, user_token: str):
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token),
        checkpointer=get_memory(),
    )
```

### System Prompt (app/agent/prompts.py)
```
You are an AI copilot for enterprise software developers.
You have access to tools that can search the codebase, query Confluence
documentation, look up Jira tickets, and query databases in natural language.

Always:
- Use tools before answering questions about code, docs, or tickets
- Cite the source of information (file path, Confluence page, Jira ticket ID)
- Be concise and technically precise
- Ask for clarification if a request is ambiguous

Never:
- Invent code that doesn't exist in the indexed codebase
- Make up Jira ticket details
- Execute database queries that modify data (SELECT only)
```

### Tool Registry (app/agent/tools.py)
At this stage, register placeholder tools that return stub responses.
Real implementations wired in SPEC-10–12.

```python
from langchain.tools import tool

def get_tools(user_token: str) -> list:
    @tool
    def search_codebase(query: str) -> str:
        """Search the paperless-ngx codebase for relevant code."""
        return f"[STUB — implemented in SPEC-10] query: {query}"

    @tool
    def search_confluence(query: str) -> str:
        """Search Confluence documentation for relevant pages."""
        return f"[STUB — implemented in SPEC-11] query: {query}"

    @tool
    def search_jira(query: str) -> str:
        """Search Jira for relevant tickets."""
        return f"[STUB — implemented in SPEC-12] query: {query}"

    return [search_codebase, search_confluence, search_jira]
```

### Memory (app/agent/memory.py)
Use LangGraph's Redis checkpointer for conversation persistence.
Session key format: `session:{session_id}`

```python
from langgraph.checkpoint.redis import RedisSaver
from app.config import get_settings

def get_memory() -> RedisSaver:
    return RedisSaver.from_conn_string(get_settings().redis_url)
```

### Chat Route (app/api/routes/chat.py)
```python
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.agent.core import build_agent

router = APIRouter()

class ChatRequest(BaseModel):
    message: str
    session_id: str
    user_token: str = "dev-token"  # replaced by middleware in SPEC-16

@router.post("/chat")
async def chat(request: ChatRequest):
    agent = build_agent(request.session_id, request.user_token)

    async def stream():
        async for chunk in agent.astream(
            {"messages": [HumanMessage(content=request.message)]},
            config={"configurable": {"thread_id": request.session_id}},
        ):
            if "messages" in chunk:
                for msg in chunk["messages"]:
                    if hasattr(msg, "content") and msg.content:
                        yield f"data: {msg.content}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
```

## Test Plan

`tests/unit/test_agent_core.py`:
- Assert `build_agent()` returns a compiled LangGraph agent (mocked LLM)
- Assert the agent invokes the correct tool based on a query (mocked tool responses)
- Assert errors in tools are caught and returned as user-facing messages

`tests/unit/test_agent_memory.py`:
- Assert conversation history is stored after first turn (mocked Redis)
- Assert second turn receives first turn's context

`tests/unit/test_chat_route.py`:
- Assert `POST /api/chat` returns `text/event-stream` content type
- Assert streaming response contains `data: [DONE]` at the end
- Assert missing `session_id` returns 422

## Files Created / Modified
```
backend/
├── app/
│   ├── agent/
│   │   ├── __init__.py    (new)
│   │   ├── core.py        (new)
│   │   ├── tools.py       (new — stubs)
│   │   ├── memory.py      (new)
│   │   └── prompts.py     (new)
│   └── api/
│       └── routes/
│           └── chat.py    (updated — replaces 501 stub)
├── requirements.txt       (updated — langgraph, langchain, redis)
└── tests/
    └── unit/
        ├── test_agent_core.py
        ├── test_agent_memory.py
        └── test_chat_route.py
```
