"""Natural language database query endpoint."""
from uuid import uuid4

from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.cache.response_cache import make_response_key, response_cache_get, response_cache_set
from app.models.auth import UserContext
from app.models.query import QueryRequest

router = APIRouter(tags=["query"])


@router.post("/query")
async def nl_query(
    request: QueryRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Execute a natural language database query and return formatted results."""
    cache_key = make_response_key(request.question, user.scopes, "query")

    cached = await response_cache_get(cache_key)
    if cached:
        return {"answer": cached}

    # Per-request thread_id: NL query is stateless, no multi-turn history needed.
    thread_id = str(uuid4())
    agent, audit_cb = build_agent(
        thread_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="query",
        user_id=user.user_id,
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [audit_cb],
    }
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content=request.question)]},
        config=config,
    )
    answer: str = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage) and isinstance(m.content, str)
        ),
        "",
    )
    if answer:
        await response_cache_set(cache_key, answer, "query")
    return {"answer": answer}
