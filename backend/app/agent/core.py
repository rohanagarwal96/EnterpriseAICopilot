"""LangGraph ReAct agent factory."""
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent

from app.agent.memory import get_memory
from app.agent.prompts import (
    CODE_SUGGESTION_PROMPT,
    DEFAULT_PROMPT,
    DOC_GENERATION_PROMPT,
    NL_QUERY_PROMPT,
)
from app.agent.sql_tools import get_sql_tools
from app.agent.tools import get_tools
from app.api.middleware.audit import AuditCallbackHandler
from app.llm import get_llm

SYSTEM_PROMPTS: dict[str, str] = {
    "default": DEFAULT_PROMPT,
    "code": CODE_SUGGESTION_PROMPT,
    "docs": DOC_GENERATION_PROMPT,
    "query": NL_QUERY_PROMPT,
}


def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
    mode: str = "default",
    user_id: str = "",
) -> tuple[CompiledStateGraph, AuditCallbackHandler]:  # type: ignore[type-arg]
    """Build a compiled LangGraph ReAct agent and its audit callback.

    Returns:
        Tuple of (agent, audit_cb). Callers must add audit_cb to RunnableConfig:
        config["callbacks"] = [audit_cb]
    """
    system_prompt = SYSTEM_PROMPTS.get(mode, DEFAULT_PROMPT)
    tools = get_tools(user_token=user_token, user_scopes=user_scopes)
    if mode == "query":
        tools = tools + get_sql_tools()
    audit_cb = AuditCallbackHandler(
        session_id=session_id, user_id=user_id, mode=mode
    )
    agent = create_react_agent(
        model=get_llm(streaming=True),
        tools=tools,
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
    return agent, audit_cb
