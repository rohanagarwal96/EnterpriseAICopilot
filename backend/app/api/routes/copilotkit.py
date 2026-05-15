"""CopilotKit AG-UI protocol endpoint."""
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from jose import JWTError, jwt
from langgraph.graph.state import CompiledStateGraph

from app.agent.core import build_agent
from app.config import get_settings

logger = structlog.get_logger()


def _agents_factory(context: dict[str, Any]) -> list[LangGraphAGUIAgent]:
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
        logger.exception("copilotkit_build_agent_failed", user_id=user_id)
        raise ValueError("Failed to build agent") from exc
    return [LangGraphAGUIAgent(name="copilot", graph=agent)]


sdk = CopilotKitRemoteEndpoint(
    agents=_agents_factory  # type: ignore[arg-type]  # SDK stubs don't type callable agents
)
