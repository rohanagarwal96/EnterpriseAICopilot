"""CopilotKit AG-UI protocol endpoint."""
from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import structlog
from copilotkit import CopilotKitRemoteEndpoint, LangGraphAGUIAgent
from copilotkit.sdk import CopilotKitContext
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from starlette.responses import StreamingResponse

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


@copilotkit_info_router.post("/", response_model=None)
async def _copilotkit_single_post(request: Request) -> Response:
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

    try:
        body = await request.json()
    except Exception:
        body = {}

    method: str = body.get("method", "")

    if method in ("agent/run", "agent/connect"):
        params: dict[str, Any] = body.get("params", {})
        run_body: dict[str, Any] = body.get("body", {}) or {}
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

        # The sidebar uses stateless=True (fresh MemorySaver per request), so
        # full conversation history must come from the frontend payload.
        # LangGraph strictly validates that every AIMessage with tool_calls is
        # immediately followed by a ToolMessage (INVALID_CHAT_HISTORY error).
        # The frontend includes tool-call AIMessages in its history but the
        # corresponding ToolMessages have mismatched IDs after round-tripping.
        # Safest approach: pass only user and final-response assistant messages
        # (assistant messages without tool_calls). The agent will re-invoke tools
        # on each turn as needed — the history provides conversational context.
        raw_messages = run_body.get("messages") or []
        messages_for_agent = [
            m for m in raw_messages
            if m.get("role") not in ("tool",)
            and not (m.get("role") == "assistant" and m.get("toolCalls"))
            and not (m.get("role") == "assistant" and m.get("tool_calls"))
        ]

        run_input = RunAgentInput(
            thread_id=run_body.get("threadId") or str(uuid4()),
            run_id=str(uuid4()),
            state=run_body.get("state") or {},
            messages=messages_for_agent,
            tools=[],
            context=[],
            forwarded_props=None,
        )

        async def _sse_stream() -> AsyncGenerator[str, None]:
            import json as _json

            # @ag-ui/core's EventSchemas validates each event by type (SCREAMING_SNAKE_CASE).
            # Skip LangGraph-internal types that have no matching schema or wrong field shapes.
            skip_types = {
                "RAW", "STEP_STARTED", "STEP_FINISHED",
                "NODE_STARTED", "NODE_FINISHED",
                "STATE_SNAPSHOT", "STATE_DELTA", "MESSAGES_SNAPSHOT",
            }

            event_count = 0
            async for event in agent.run(run_input):  # type: ignore[no-untyped-call,misc]
                event_count += 1
                try:
                    evt = event.model_dump(by_alias=True)
                except Exception:
                    evt = event if isinstance(event, dict) else {}

                py_type: str = evt.get("type", "")
                logger.info("copilotkit_stream_event", n=event_count, type=py_type)

                if py_type in skip_types:
                    continue

                # Strip internal fields and null-valued optional fields.
                # @ag-ui/core EventSchemas validates strict types: a field declared
                # as `string` (not `string | null`) causes parse() to call r.error()
                # and terminate the entire RxJS stream when it receives null.
                evt.pop("timestamp", None)
                evt.pop("rawEvent", None)
                evt = {k: v for k, v in evt.items() if v is not None}

                yield f"data: {_json.dumps(evt)}\n\n"

        return StreamingResponse(_sse_stream(), media_type="text/event-stream")

    # Default: info (method == "" or method == "info")
    info_context: dict[str, Any] = {
        "properties": body.get("properties", {}),
        "frontend_url": body.get("frontendUrl"),
        "headers": request.headers,
    }
    return JSONResponse(sdk.info(context=info_context))  # type: ignore[arg-type,misc]

logger = structlog.get_logger()


class _Agent(LangGraphAGUIAgent):  # type: ignore[misc]
    """Wraps LangGraphAGUIAgent for copilotkit 0.1.89 compatibility.

    Fixes two issues:
    1. dict_repr() — super().dict_repr() fails because LangGraphAgent doesn't
       define it; we return a plain dict directly.
    2. execute() — Agent base class declares it abstract but LangGraphAGUIAgent
       never implements it; the SDK calls agent.execute() on the REST transport
       path (/agent/{name}/run). We implement it by building a RunAgentInput
       and delegating to self.run().
    """

    def dict_repr(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": getattr(self, "description", "") or "",
            "type": "langgraph_agui",
        }

    def execute(  # type: ignore[override]
        self,
        *,
        state: dict[str, Any],
        messages: list[Any],
        thread_id: str,
        node_name: str | None = None,
        config: dict[str, Any] | None = None,
        actions: list[Any] | None = None,
        meta_events: list[Any] | None = None,
        **_kwargs: Any,
    ) -> "AsyncGenerator[str, None]":
        """Bridge the SDK's execute() call to LangGraphAGUIAgent.run().

        Returns an async generator that yields NDJSON lines — consumed by
        handle_execute_agent's StreamingResponse(events, media_type="application/json").
        """
        import json as _json
        from uuid import uuid4

        from ag_ui.core import RunAgentInput

        messages_for_agent = [
            m for m in (messages or [])
            if (m.get("role") if isinstance(m, dict) else getattr(m, "role", "")) not in ("tool",)
            and not (
                (m.get("role") if isinstance(m, dict) else getattr(m, "role", "")) == "assistant"
                and (m.get("toolCalls") or m.get("tool_calls") if isinstance(m, dict) else getattr(m, "tool_calls", None))
            )
        ]
        run_input = RunAgentInput(
            thread_id=thread_id,
            run_id=str(uuid4()),
            state=state or {},
            messages=messages_for_agent,
            tools=[],
            context=[],
            forwarded_props=None,
        )

        skip_types = {
            "RAW", "STEP_STARTED", "STEP_FINISHED",
            "NODE_STARTED", "NODE_FINISHED",
            "STATE_SNAPSHOT", "STATE_DELTA", "MESSAGES_SNAPSHOT",
        }

        msg_id = str(uuid4())

        async def _ndjson_stream() -> "AsyncGenerator[str, None]":
            try:
                async for event in self.run(run_input):  # type: ignore[no-untyped-call,misc]
                    try:
                        evt = event.model_dump(by_alias=True)
                    except Exception:
                        evt = event if isinstance(event, dict) else {}

                    py_type: str = evt.get("type", "")
                    if py_type in skip_types:
                        continue

                    evt.pop("timestamp", None)
                    evt.pop("rawEvent", None)
                    evt = {k: v for k, v in evt.items() if v is not None}

                    yield _json.dumps(evt) + "\n"
            except Exception as exc:
                # Emit a visible error message so the user isn't left with silence.
                logger.error("agent_execute_error", error=str(exc))
                error_text = f"⚠️ Agent error: {exc}"
                yield _json.dumps({"type": "TEXT_MESSAGE_START", "messageId": msg_id, "role": "assistant"}) + "\n"
                yield _json.dumps({"type": "TEXT_MESSAGE_CONTENT", "messageId": msg_id, "delta": error_text}) + "\n"
                yield _json.dumps({"type": "TEXT_MESSAGE_END", "messageId": msg_id}) + "\n"

        return _ndjson_stream()


class _SDK(CopilotKitRemoteEndpoint):  # type: ignore[misc]
    """Fixes the agents format mismatch between Python SDK 0.1.89 and JS Core 1.57.1.

    The Python SDK's info() returns:
        {"agents": [{"name": "default", "description": "", "type": "langgraph_agui"}]}

    The JS Core's AgentRegistry.fetchRuntimeInfoSingle() calls
    Object.entries(runtimeInfo.agents) and expects agents to be a dict keyed by
    agent ID, not an array. With an array, Object.entries gives numeric indices
    ("0", "1") instead of names, so getAgent("default") always returns undefined.

    We transform the response so agents is a dict: {"default": {description, capabilities}}.
    """

    def info(self, *, context: CopilotKitContext) -> dict[str, Any]:  # type: ignore[override,misc]
        original = super().info(context=context)
        agents_list: list[dict[str, Any]] = original.get("agents", [])  # type: ignore[assignment,misc]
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
            stateless=True,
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
    agents=_agents_factory  # type: ignore[arg-type,misc]
)
