"""CopilotKit AG-UI protocol endpoint."""
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from jose import JWTError, jwt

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


def _agents_factory(context: dict[str, Any]) -> list[_Agent]:
    """Build a per-request LangGraph agent using the JWT from request headers.

    CopilotKit calls this factory for both /info (GET) and /agent/… (POST) requests.
    We always build the real agent — build_agent() is cheap (no LLM calls) and
    the agent must be named "default" because CopilotKit's useAgent hook uses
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
        # logger.exception crashes Python 3.12 (structlog 25.x passes
        # locals_hide_dunder=True which requires Python 3.13+).
        logger.error(
            "copilotkit_build_agent_failed", user_id=user_id, error=str(exc)
        )
        raise ValueError("Failed to build agent") from exc

    # Agent must be named "default" — CopilotKit's useAgent hook resolves
    # DEFAULT_AGENT_ID = "default" when no agent prop is set on <CopilotKit>.
    return [_Agent(name="default", graph=agent)]


sdk = CopilotKitRemoteEndpoint(
    agents=_agents_factory  # type: ignore[arg-type]  # SDK stubs don't type callable agents
)
