"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.cache.response_cache import make_response_key, response_cache_get, response_cache_set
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
        try:
            await retrieve(retrieval_query, scopes=user.scopes)
        except Exception:  # noqa: BLE001
            logger.warning("rag_prewarm_failed", query_len=len(retrieval_query))

    cache_key = make_response_key(message, user.scopes, request.mode)

    if not request.no_cache:
        cached = await response_cache_get(cache_key)
        if cached:
            async def _stream_cached() -> AsyncGenerator[str, None]:
                yield f"data: {cached}\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(_stream_cached(), media_type="text/event-stream")

    agent, audit_cb = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode=request.mode,
        user_id=user.user_id,
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": request.session_id},
        "callbacks": [audit_cb],
    }

    async def stream_tokens() -> AsyncGenerator[str, None]:
        accumulated: list[str] = []
        try:
            async for event in agent.astream_events(
                {"messages": [HumanMessage(content=message)]},
                config=config,
                version="v2",
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if chunk.content:
                        accumulated.append(chunk.content)
                        yield f"data: {chunk.content}\n\n"
        except Exception as exc:  # noqa: BLE001
            yield f"data: [ERROR] {exc}\n\n"
        else:
            if accumulated and not request.no_cache:
                await response_cache_set(cache_key, "".join(accumulated), request.mode)
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream_tokens(), media_type="text/event-stream")
