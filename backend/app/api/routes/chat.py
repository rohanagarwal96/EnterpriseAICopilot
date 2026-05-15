"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.chat import ChatRequest
from app.rag.retriever import retrieve

logger = structlog.get_logger()

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    user: UserContext = CurrentUser,
) -> StreamingResponse:
    """Stream agent responses as Server-Sent Events (text/event-stream)."""
    message = request.message

    if request.context and request.context.current_file_path:
        file_header = (
            f"[Current file: {request.context.current_file_path}, "
            f"line {request.context.cursor_line}]\n"
        )
        if request.context.current_file_content:
            file_header += f"```\n{request.context.current_file_content}\n```\n"
        message = file_header + "\n" + message

    if request.mode == "code" and request.context and request.context.current_file_content:
        retrieval_query = f"{request.message}\n{request.context.current_file_content}"
        # Pre-warms the backend RAG Redis cache (keyed by query+scopes).
        # Note: the agent's search_codebase tool routes through the MCP server
        # and queries Qdrant directly — it does NOT share this cache path.
        # This pre-warm benefits future direct-RAG calls, not the agent tool.
        try:
            await retrieve(retrieval_query, scopes=user.scopes)
        except Exception:  # noqa: BLE001
            logger.warning("rag_prewarm_failed", query_len=len(retrieval_query))

    agent = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode=request.mode,
    )
    config: RunnableConfig = {"configurable": {"thread_id": request.session_id}}

    async def stream_tokens() -> AsyncGenerator[str, None]:
        try:
            async for event in agent.astream_events(
                {"messages": [HumanMessage(content=message)]},
                config=config,
                version="v2",
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if chunk.content:
                        yield f"data: {chunk.content}\n\n"
        except Exception as exc:  # noqa: BLE001
            yield f"data: [ERROR] {exc}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream_tokens(), media_type="text/event-stream")
