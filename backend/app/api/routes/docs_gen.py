"""Documentation generation endpoint."""
from typing import Any, cast
from uuid import uuid4

import structlog
from fastapi import APIRouter
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.agent.doc_prompt import build_doc_prompt
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.docs import DocGenerationRequest
from app.utils.md_to_confluence import convert as md_to_confluence

logger = structlog.get_logger()
router = APIRouter(tags=["docs"])


@router.post("/docs/generate")
async def generate_docs(
    request: DocGenerationRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Generate documentation for a file, symbol, or inline source."""
    # Use a per-request thread_id so each docs call starts from a clean slate.
    # The session_id from the request is used for logging only; docs generation
    # has no multi-turn state to preserve across requests.
    thread_id = str(uuid4())
    agent, audit_cb = build_agent(
        thread_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="docs",
        user_id=user.user_id,
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [audit_cb],
    }
    raw_result: Any = await agent.ainvoke(
        {"messages": [HumanMessage(content=build_doc_prompt(request))]},
        config=config,
    )
    messages = cast(list[BaseMessage], raw_result["messages"])
    raw_content = next(
        (m.content for m in reversed(messages) if isinstance(m, AIMessage)),
        "",
    )
    documentation: str = raw_content if isinstance(raw_content, str) else ""
    if not documentation:
        logger.warning("docs_generation_empty_result", session_id=request.session_id)
    if request.format == "confluence":
        documentation = md_to_confluence(documentation)
    return {"documentation": documentation}
