"""LangGraph ReAct agent factory."""
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import create_react_agent

from app.agent.memory import get_memory
from app.agent.prompts import DEFAULT_PROMPT
from app.agent.tools import get_tools
from app.llm import get_llm


def build_agent(
    session_id: str,
    user_token: str,
    user_scopes: list[str],
) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a compiled LangGraph ReAct agent for the given session and user."""
    return create_react_agent(
        model=get_llm(streaming=True),
        tools=get_tools(user_token=user_token, user_scopes=user_scopes),
        checkpointer=get_memory(),
        prompt=DEFAULT_PROMPT,
    )
