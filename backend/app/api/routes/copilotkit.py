"""CopilotKit AG-UI protocol endpoint."""
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from copilotkit.sdk import CopilotKitContext
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from jose import JWTError, jwt

from app.agent.core import build_agent
from app.config import get_settings

# ---------------------------------------------------------------------------
# REST /info endpoint — must be registered before add_fastapi_endpoint's
# catch-all so the JS Core detects REST transport and routes execution
# requests to /agent/{name}/run instead of the single-endpoint path.
# ---------------------------------------------------------------------------
copilotkit_info_router = APIRouter()


@copilotkit_info_router.get("/info")
async def _copilotkit_rest_info(request: Request) -> JSONResponse:
    """Return agent metadata in the dict format that JS Core 1.57.1 expects.

    fetchRuntimeInfoAutoDetect() tries GET {runtimeUrl}/info first.  If this
    returns 200, the JS Core switches to REST transport so execution requests
    go to POST /agent/{name}/run — a path the Python SDK handles correctly.
    In single-endpoint mode all requests land on POST / (the info handler)
    so execution never runs.
    """
    return JSONResponse({
        "agents": {
            "default": {
                "description": "",
                "capabilities": {},
            }
        },
        "actions": {},
        "sdkVersion": "rest-compat",
    })


@copilotkit_info_router.get("/threads")
async def _copilotkit_threads(request: Request) -> JSONResponse:
    """Return an empty thread list."""
    return JSONResponse({"threads": [], "nextCursor": None})


@copilotkit_info_router.post("/")
async def _copilotkit_single_post(request: Request):
    """Handle single-endpoint POST requests.

    CopilotSidebar defaults to useSingleEndpoint=true so ALL requests
    (info and execution) arrive at POST /api/copilotkit/ as a JSON envelope:
        {"method": "agent/run", "params": {"agentId": "default"}, "body": {...}}

    For execution we call agent.run() (the AG-UI async generator) directly
    and stream the events as SSE.  The SDK's execute_agent() calls
    agent.execute() which does not exist on LangGraphAGUIAgent, so we
    bypass the SDK execution path entirely.
    """
    from ag_ui.core import RunAgentInput
    from starlette.responses import StreamingResponse

    try:
        body = await request.json()
    except Exception:
        body = {}

    method: str = body.get("method", "")

    if method in ("agent/run", "agent/connect"):
        params: dict = body.get("params", {})
        run_body: dict = body.get("body", {}) or {}
        agent_name: str = params.get("agentId", "default")

        context: dict[str, Any] = {
            "properties": run_body.get("properties", {}),
            "frontend_url": run_body.get("frontendUrl"),
            "headers": request.headers,
        }

        logger.info("copilotkit_execution_start", method=method, agent=agent_name,
                    thread_id=run_body.get("threadId", "")[:8])

        # Build the agent — _agents_factory validates the JWT and constructs it.
        try:
            agents = _agents_factory(context)
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=401)

        agent = next((a for a in agents if a.name == agent_name), None)
        if agent is None:
            return JSONResponse({"error": f"Agent '{agent_name}' not found"}, status_code=404)

        run_input = RunAgentInput(
            thread_id=run_body.get("threadId") or str(uuid4()),
            run_id=str(uuid4()),
            state=run_body.get("state") or {},
            messages=run_body.get("messages") or [],
            tools=[],
            context=[],
            forwarded_props=None,
        )

        async def _sse_stream():
            import json as _json

            # JS Core 1.57.1's EventSchemas uses discriminated union: any event
            # with an unrecognised type calls r.error() and terminates the stream.
            # Only emit the subset that passes validation.  RAW, STEP_*, NODE_*,
            # STATE_SNAPSHOT (schema mismatch) and MESSAGES_SNAPSHOT are skipped.
            _TYPE_MAP: dict[str, str] = {
                "TEXT_MESSAGE_START":   "TextMessageStart",
                "TEXT_MESSAGE_CONTENT": "TextMessageContent",
                "TEXT_MESSAGE_END":     "TextMessageEnd",
                "TOOL_CALL_START":      "ActionExecutionStart",
                "TOOL_CALL_ARGS":       "ActionExecutionArgs",
                "TOOL_CALL_END":        "ActionExecutionEnd",
                "TOOL_CALL_RESULT":     "ActionExecutionResult",
                "CUSTOM":               "MetaEvent",
                "RUN_STARTED":          "RunStarted",
                "RUN_FINISHED":         "RunFinished",
                "RUN_ERROR":            "RunError",
            }

            event_count = 0
            async for event in agent.run(run_input):
                event_count += 1
                try:
                    evt = event.model_dump(by_alias=True)
                except Exception:
                    evt = event if isinstance(event, dict) else {}

                py_type: str = evt.get("type", "")
                logger.info("copilotkit_stream_event", n=event_count, type=py_type)

                js_type = _TYPE_MAP.get(py_type)
                if js_type is None:
                    continue  # skip RAW, STEP_*, NODE_*, STATE_SNAPSHOT, etc.

                evt["type"] = js_type

                # Semantic field renames
                if py_type == "TEXT_MESSAGE_CONTENT" and "delta" in evt:
                    evt["content"] = evt.pop("delta")
                elif py_type == "TOOL_CALL_ARGS" and "delta" in evt:
                    evt["args"] = evt.pop("delta")
                elif py_type == "TOOL_CALL_START":
                    if "toolCallId" in evt:
                        evt["actionExecutionId"] = evt.pop("toolCallId")
                    if "toolCallName" in evt:
                        evt["actionName"] = evt.pop("toolCallName")
                elif py_type in ("TOOL_CALL_ARGS", "TOOL_CALL_END"):
                    if "toolCallId" in evt:
                        evt["actionExecutionId"] = evt.pop("toolCallId")

                # Strip internal fields the JS validator rejects
                evt.pop("timestamp", None)
                evt.pop("rawEvent", None)

                yield f"data: {_json.dumps(evt)}\n\n"

        return StreamingResponse(_sse_stream(), media_type="text/event-stream")

    # Default: info (method == "" or method == "info")
    info_context: dict[str, Any] = {
        "properties": body.get("properties", {}),
        "frontend_url": body.get("frontendUrl"),
        "headers": request.headers,
    }
    return JSONResponse(sdk.info(context=info_context))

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
