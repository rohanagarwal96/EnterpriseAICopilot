"""CopilotKit AG-UI protocol endpoint."""
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from jose import JWTError, jwt
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent.core import build_agent
from app.config import get_settings

logger = structlog.get_logger()


class _Agent(LangGraphAGUIAgent):
    """Subclass that fixes the broken super().dict_repr() call in copilotkit 0.1.89.

    LangGraphAGUIAgent inherits from ag_ui_langgraph.LangGraphAgent which does
    NOT define dict_repr(), so super().dict_repr() raises AttributeError.  We
    reconstruct the expected return value directly from self.name / self.description.
    """

    def dict_repr(self) -> dict:  # type: ignore[override]
        return {
            "name": self.name,
            "description": getattr(self, "description", "") or "",
            "type": "langgraph_agui",
        }


def _passthrough(state: MessagesState) -> MessagesState:
    return state


# Minimal compiled graph used for info-only requests.  CopilotKitRemoteEndpoint
# only needs the agent *name* when answering GET /api/copilotkit/ — the real
# agent is built on execution requests.  LangGraph requires at least one edge
# from START, so we include a no-op passthrough node.
_stub_builder: StateGraph = StateGraph(MessagesState)
_stub_builder.add_node("pass", _passthrough)
_stub_builder.add_edge(START, "pass")
_stub_builder.add_edge("pass", END)
_INFO_STUB_GRAPH: CompiledStateGraph = _stub_builder.compile()  # type: ignore[type-arg]


def _is_execution_request(context: dict[str, Any]) -> bool:
    """Return True when CopilotKit is about to run the agent (not just list it)."""
    # Execution requests carry a thread_id supplied by the CopilotKit frontend.
    return bool(context.get("thread_id") or context.get("threadId"))


def _agents_factory(context: dict[str, Any]) -> list[_Agent]:
    """Build a per-request LangGraph agent using the JWT from request headers."""
    headers: dict[str, str] = context.get("headers", {})
    auth_header = headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        raise ValueError("Missing authorization token")

    token = auth_header[len("Bearer "):]
    s = get_settings()
    try:
        payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid authorization token") from exc

    user_id: str = payload.get("sub", "unknown")
    scopes_raw: str | list[str] = payload.get("scopes", [])
    scopes: list[str] = (
        scopes_raw.split(",") if isinstance(scopes_raw, str) else list(scopes_raw)
    )

    # Info requests only need the agent name — skip the expensive LLM build.
    if not _is_execution_request(context):
        logger.info("copilotkit_agent_info", user_id=user_id)
        return [_Agent(name="copilot", graph=_INFO_STUB_GRAPH)]

    logger.info("copilotkit_agent_factory", user_id=user_id, scopes=scopes)

    agent: CompiledStateGraph  # type: ignore[type-arg]
    try:
        agent, _ = build_agent(
            session_id=str(uuid4()),
            user_token=token,
            user_scopes=scopes,
            mode="default",
            user_id=user_id,
        )
    except Exception as exc:
        # logger.exception is avoided here: structlog 25.x passes
        # locals_hide_dunder=True to traceback.TracebackException, which
        # requires Python 3.13+ and crashes on 3.12.
        logger.error(
            "copilotkit_build_agent_failed", user_id=user_id, error=str(exc)
        )
        raise ValueError("Failed to build agent") from exc

    return [_Agent(name="copilot", graph=agent)]


sdk = CopilotKitRemoteEndpoint(
    agents=_agents_factory  # type: ignore[arg-type]  # SDK stubs don't type callable agents
)
