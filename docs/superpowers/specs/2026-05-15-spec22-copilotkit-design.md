# SPEC-22 Design: CopilotKit Integration

**Date:** 2026-05-15
**Spec:** SPEC-22 — CopilotKit Integration
**Status:** Approved, ready for implementation

---

## Goal

Scaffold the React frontend and wire CopilotKit to the FastAPI backend, producing a running
application with a functional chat sidebar that streams responses from the LangGraph agent.
All subsequent frontend specs (SPEC-23, 24, 25) build on top of this foundation.

---

## Architecture

```
Browser
  └── CopilotKit UI (React, port 3000)
        ├── VITE_DEV_JWT_TOKEN  →  Authorization header on every request
        └── VITE_API_BASE_URL   →  http://localhost:8000

FastAPI backend (port 8000)
  └── POST /api/copilotkit
        ├── CurrentUser dependency  →  validates JWT, raises 401 if invalid
        ├── _request_user.set(user)  →  ContextVar set in route handler
        └── sdk.handle(request)  →  CopilotKit SDK processes request
              └── copilotkit_agent_factory()
                    └── build_agent(session_id, user_token, user_scopes, ...)
                          └── CompiledStateGraph (LangGraph ReAct agent)
```

**Key decisions:**
- Auth uses `CurrentUser` FastAPI dependency (same as `/api/chat`) — no middleware change needed.
  Unauthenticated requests get 401 before the factory is called.
- User context flows: route handler sets `_request_user` ContextVar → factory reads it.
  `ContextVar` is asyncio-task-local; no cross-request leakage.
- `build_agent()` returns `(CompiledStateGraph, AuditCallbackHandler)`. The factory returns
  only the graph — `AuditCallbackHandler` is discarded for CopilotKit calls.
- Frontend token is read from `VITE_DEV_JWT_TOKEN` env var at build time via `import.meta.env`.
  Token is never written to localStorage.

---

## Frontend Scaffold

### New packages

**Dependencies:**
- `@copilotkit/react-core` (latest)
- `@copilotkit/react-ui` (latest)
- `axios`

**Dev dependencies:**
- `tailwindcss`, `@tailwindcss/forms`, `postcss`, `autoprefixer`
- `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`
- `jsdom`
- `@types/node`

### New files

| File | Purpose |
|---|---|
| `frontend/index.html` | Vite entry point, mounts `#root` |
| `frontend/vite.config.ts` | Vite + React plugin; vitest config with jsdom environment |
| `frontend/tailwind.config.js` | Content paths: `./index.html`, `./src/**/*.{ts,tsx}` |
| `frontend/postcss.config.js` | Tailwind + autoprefixer |
| `frontend/src/vite-env.d.ts` | `VITE_API_BASE_URL` and `VITE_DEV_JWT_TOKEN` type declarations |
| `frontend/src/main.tsx` | React root; mounts `<CopilotKit>` provider wrapping `<App>` |
| `frontend/src/App.tsx` | App shell: main content area + `<CopilotSidebar defaultOpen>` |
| `frontend/src/index.css` | Tailwind directives + CopilotKit stylesheet import |
| `frontend/src/lib/api/client.ts` | Axios instance with Bearer token + base URL from env vars |
| `frontend/src/__tests__/App.test.tsx` | Renders app shell with CopilotKit mocked; asserts sidebar present |
| `frontend/src/__tests__/apiClient.test.ts` | Asserts Authorization header and baseURL from env |
| `frontend/.env.example` | Documents `VITE_API_BASE_URL` and `VITE_DEV_JWT_TOKEN` |
| `frontend/Dockerfile` | Node 20 Alpine; `npm ci`; exposes 3000; CMD `npm run dev -- --host 0.0.0.0` |

### Key implementation notes

**`src/vite-env.d.ts`** must declare both env vars:
```typescript
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_DEV_JWT_TOKEN: string
}
interface ImportMeta {
  readonly env: ImportMetaEnv
}
```

**`src/lib/api/client.ts`** — in-memory token, never persisted:
```typescript
const token = import.meta.env.VITE_DEV_JWT_TOKEN;

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: { Authorization: `Bearer ${token}` },
});
```

**`src/main.tsx`** — CopilotKit provider with auth headers:
```tsx
const runtimeUrl = `${import.meta.env.VITE_API_BASE_URL}/api/copilotkit`;
const token = import.meta.env.VITE_DEV_JWT_TOKEN;

<CopilotKit runtimeUrl={runtimeUrl} headers={{ Authorization: `Bearer ${token}` }}>
  <App />
</CopilotKit>
```

**`src/App.tsx`** — sidebar layout:
```tsx
<div className="flex h-screen">
  <main className="flex-1 overflow-auto p-4">
    <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
    {/* Feature panels added in SPEC-23, 24, 25 */}
  </main>
  <CopilotSidebar
    defaultOpen={true}
    instructions="You are an AI copilot for developers working on paperless-ngx."
    labels={{ title: "Dev Copilot", placeholder: "Ask about the codebase..." }}
  />
</div>
```

**Existing `tsconfig.json`** has `noUnusedLocals: true` and `noUnusedParameters: true` — all new
code must satisfy strict mode. `npm run typecheck` must pass with zero errors.

---

## Backend Route

### Auth design note

Auth is implemented as a FastAPI **dependency** (`get_current_user` / `CurrentUser = Depends(...)`),
not as middleware. It never sets `request.state.user`. Therefore the CopilotKit route uses
`CurrentUser` directly — the same pattern as `/api/chat`, `/api/docs/generate`, etc.

No separate middleware is needed. No `UserContextMiddleware`.

### New file: `backend/app/api/routes/copilotkit.py`

```python
from contextvars import ContextVar
from uuid import uuid4

from fastapi import APIRouter, Request
from copilotkit import CopilotKitSDK, LangGraphAgent
from langgraph.graph.state import CompiledStateGraph

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext

router = APIRouter(tags=["copilotkit"])

# asyncio-task-local; set in route handler before SDK processes the request
_request_user: ContextVar[UserContext | None] = ContextVar("request_user", default=None)


def copilotkit_agent_factory(**kwargs) -> CompiledStateGraph:
    """Factory callable passed to LangGraphAgent. Called per-request by CopilotKit SDK."""
    user = _request_user.get()
    assert user is not None, "UserContext not set — ensure CurrentUser dep runs first"
    agent, _ = build_agent(
        session_id=str(uuid4()),
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="default",
        user_id=user.user_id,
    )
    return agent


sdk = CopilotKitSDK(agents=[
    LangGraphAgent(name="copilot", agent=copilotkit_agent_factory)
])


@router.post("/copilotkit")
async def copilotkit_handler(
    request: Request,
    user: UserContext = CurrentUser,  # validates JWT, raises 401 if invalid
):
    """CopilotKit protocol endpoint. JWT-protected via CurrentUser dependency."""
    _request_user.set(user)  # make user context available to copilotkit_agent_factory
    # Note: verify the exact SDK method name against the installed copilotkit package.
    # Likely: sdk.handle(request) or sdk.process_request(request).
    # If sdk exposes neither, replace with add_fastapi_endpoint in main.py and use
    # a JWTStateMiddleware that sets _request_user for /api/copilotkit requests.
    return await sdk.handle(request)
```

### Changes to `backend/app/main.py`

1. Import `router` from `copilotkit.py` and include it with `/api` prefix (same as other routes).
2. No `add_fastapi_endpoint` call and no new middleware needed.

```python
from app.api.routes import admin, chat, copilotkit, docs_gen, health, nl_query

# In create_app(), with existing include_router calls:
app.include_router(copilotkit.router, prefix="/api")
```

### New Python dependency

Add `copilotkit` to `backend/requirements.txt`.

---

## Docker

Uncomment and fill in the `frontend` service in `docker-compose.yml`:

```yaml
frontend:
  build: ./frontend
  container_name: copilot-frontend
  ports:
    - "3000:3000"
  depends_on:
    backend:
      condition: service_healthy
  environment:
    - VITE_API_BASE_URL=http://localhost:8000
    - VITE_DEV_JWT_TOKEN=${DEV_JWT_TOKEN}
  networks:
    - copilot-net
```

Also add `DEV_JWT_TOKEN` to `.env.example` with description.

---

## Tests

### `frontend/src/__tests__/apiClient.test.ts`
- Mock `import.meta.env` via vitest's `importMeta.env` config
- Assert `apiClient.defaults.headers.Authorization === "Bearer test-token"`
- Assert `apiClient.defaults.baseURL === "http://test-backend"`

### `frontend/src/__tests__/App.test.tsx`
CopilotKit packages fully mocked so tests run without network or SDK dependencies:
```typescript
vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({ children }: { children: React.ReactNode }) => <>{children}</>
}))
vi.mock('@copilotkit/react-ui', () => ({
  CopilotSidebar: () => <div data-testid="copilot-sidebar" />
}))
```
- Assert app renders without crashing
- Assert `data-testid="copilot-sidebar"` is in the DOM
- Assert heading `Enterprise AI Copilot` is visible

No backend tests for `/api/copilotkit` — the SDK endpoint is an integration concern verified by
the manual smoke test: open `http://localhost:3000`, type "hello", confirm streamed response.

---

## Acceptance Criteria (from SPEC-22)

1. `docker-compose up -d frontend` starts the React dev server on port 3000
2. `http://localhost:3000` loads without errors
3. CopilotKit chat sidebar is visible and functional
4. Typing "hello" produces a streamed response from the agent
5. Every API request includes `Authorization: Bearer <token>` header
6. `npm run typecheck` passes with no errors
7. `npm run lint` passes with no errors

---

## Files Created / Modified

**Frontend (new):**
- `frontend/index.html`
- `frontend/vite.config.ts`
- `frontend/tailwind.config.js`
- `frontend/postcss.config.js`
- `frontend/src/vite-env.d.ts`
- `frontend/src/main.tsx`
- `frontend/src/App.tsx`
- `frontend/src/index.css`
- `frontend/src/lib/api/client.ts`
- `frontend/src/__tests__/App.test.tsx`
- `frontend/src/__tests__/apiClient.test.ts`
- `frontend/.env.example`
- `frontend/Dockerfile`

**Frontend (modified):**
- `frontend/package.json` — new dependencies

**Backend (new):**
- `backend/app/api/routes/copilotkit.py`

**Backend (modified):**
- `backend/app/main.py` — include `copilotkit.router` with `/api` prefix
- `backend/requirements.txt` — add `copilotkit`

**Infrastructure (modified):**
- `docker-compose.yml` — uncomment and fill frontend service
- `.env.example` — add `DEV_JWT_TOKEN`
