"""FastAPI application factory."""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from copilotkit.integrations.fastapi import add_fastapi_endpoint
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.copilotkit_auth import CopilotKitAuthMiddleware
from app.api.middleware.errors import register_error_handlers
from app.api.middleware.logging import LoggingMiddleware
from app.api.routes import admin, chat, docs_gen, health, nl_query
from app.api.routes.copilotkit import copilotkit_info_router, sdk
from app.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialise shared resources on startup and clean up on shutdown."""
    from app.agent.memory import init_memory
    await init_memory()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    s = get_settings()
    app = FastAPI(title="Enterprise AI Copilot", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(CopilotKitAuthMiddleware)

    app.include_router(health.router)
    app.include_router(chat.router, prefix="/api")
    app.include_router(docs_gen.router, prefix="/api")
    app.include_router(nl_query.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    # Explicit GET /info must be registered BEFORE add_fastapi_endpoint's
    # catch-all /{path:path} so the JS Core detects REST transport (not
    # single-endpoint), causing execution requests to go to the correct
    # /agent/{name}/run sub-path instead of all landing on the info handler.
    app.include_router(copilotkit_info_router, prefix="/api/copilotkit")
    add_fastapi_endpoint(app, sdk, "/api/copilotkit")

    register_error_handlers(app)
    return app


app = create_app()
