"""Natural language database query endpoint."""
from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.query import QueryRequest

router = APIRouter(tags=["query"])


@router.post("/query")
async def nl_query(
    request: QueryRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Execute a natural language database query and return formatted results."""
    agent, audit_cb = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="query",
        user_id=user.user_id,
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": request.session_id},
        "callbacks": [audit_cb],
    }
    result = await agent.ainvoke(  # type: ignore[call-overload]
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
    return {"answer": answer}
