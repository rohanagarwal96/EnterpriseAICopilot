"""CopilotKit AG-UI protocol endpoint."""
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from copilotkit.sdk import CopilotKitContext
from jose import JWTError, jwt

from app.agent.core import build_agent
from app.config import get_settings

logger = structlog.get_logger()


class _Agent(LangGraphAGUIAgent):
    """Fixes the broken super().dict_repr() call in copilotkit 0.1.89.

    LangGraphAGUIAgent.dict_repr() calls super().dict_repr() but its parent
    ag_ui_langgraph.LangGraphAgent does not define that method → AttributeError.
    """

    def dict_repr(self) -> dict:  # type: ignore[override]
        return {
            "name": self.name,
            "description": getattr(self, "description", "") or "",
            "type": "langgraph_agui",
        }


class _SDK(CopilotKitRemoteEndpoint):
    """Fixes the agents format mismatch between Python SDK 0.1.89 and JS Core 1.57.1.

    The Python SDK's info() returns:
        {"agents": [{"name": "default", "description": "", "type": "langgraph_agui"}]}

    The JS Core's AgentRegistry.fetchRuntimeInfoSingle() calls
    Object.entries(runtimeInfo.agents) and expects agents to be a dict keyed by
    agent ID, not an array. With an array, Object.entries gives numeric indices
    ("0", "1") instead of names, so getAgent("default") always returns undefined.

    We transform the response so agents is a dict: {"default": {description, capabilities}}.
    """

    def info(self, *, context: CopilotKitContext) -> dict:  # type: ignore[override]
        original = super().info(context=context)
        agents_list: list[dict] = original.get("agents", [])
        agents_dict = {
            a["name"]: {"description": a.get("description", ""), "capabilities": {}}
            for a in agents_list
            if "name" in a
        }
        return {**original, "agents": agents_dict}


def _agents_factory(context: dict[str, Any]) -> list[_Agent]:
    """Build a per-request LangGraph agent using the JWT from request headers.

    CopilotKit calls this for both /info and /agent/… requests.
    Agent must be named "default" — JS Core's useAgent hook uses
    DEFAULT_AGENT_ID = "default" when no agent prop is set on <CopilotKit>.
    """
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

    logger.info("copilotkit_agent_factory", user_id=user_id, scopes=scopes)

    try:
        agent, _ = build_agent(
            session_id=str(uuid4()),
            user_token=token,
            user_scopes=scopes,
            mode="default",
            user_id=user_id,
        )
    except Exception as exc:
        # Avoid logger.exception: structlog 25.x passes locals_hide_dunder=True
        # to traceback.TracebackException which requires Python 3.13+.
        logger.error(
            "copilotkit_build_agent_failed", user_id=user_id, error=str(exc)
        )
        raise ValueError("Failed to build agent") from exc

    return [_Agent(name="default", graph=agent)]


sdk = _SDK(
    agents=_agents_factory  # type: ignore[arg-type]
)
