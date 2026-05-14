"""Chat endpoint — streaming SSE response from LangChain agent."""
from collections.abc import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.chat import ChatRequest

router = APIRouter(tags=["chat"])


@router.post("/chat")
async def chat(
    request: ChatRequest,
    user: UserContext = CurrentUser,
) -> StreamingResponse:
    """Stream agent responses as Server-Sent Events (text/event-stream)."""
    agent = build_agent(request.session_id, user_token=user.raw_token, user_scopes=user.scopes)
    config: RunnableConfig = {"configurable": {"thread_id": request.session_id}}

    async def stream_tokens() -> AsyncGenerator[str, None]:
        try:
            async for event in agent.astream_events(
                {"messages": [HumanMessage(content=request.message)]},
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
