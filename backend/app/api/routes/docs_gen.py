"""Documentation generation endpoint."""
from fastapi import APIRouter
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.core import build_agent
from app.agent.doc_prompt import build_doc_prompt
from app.api.deps import CurrentUser
from app.models.auth import UserContext
from app.models.docs import DocGenerationRequest
from app.utils.md_to_confluence import convert as md_to_confluence

router = APIRouter(tags=["docs"])


@router.post("/docs/generate")
async def generate_docs(
    request: DocGenerationRequest,
    user: UserContext = CurrentUser,
) -> dict[str, str]:
    """Generate documentation for a file, symbol, or inline source."""
    agent = build_agent(
        request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="docs",
    )
    config = {"configurable": {"thread_id": request.session_id}}
    result = await agent.ainvoke(
        {"messages": [HumanMessage(content=build_doc_prompt(request))]},
        config=config,
    )
    documentation = next(
        (
            m.content
            for m in reversed(result["messages"])
            if isinstance(m, AIMessage)
        ),
        "",
    )
    if request.format == "confluence":
        documentation = md_to_confluence(documentation)
    return {"documentation": documentation}
