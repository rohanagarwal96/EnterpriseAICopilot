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
from app.agent.tools import get_tools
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
) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a compiled LangGraph ReAct agent for the given session and user."""
    system_prompt = SYSTEM_PROMPTS.get(mode, DEFAULT_PROMPT)
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token, user_scopes=user_scopes),
        checkpointer=get_memory(),
        prompt=system_prompt,
    )
