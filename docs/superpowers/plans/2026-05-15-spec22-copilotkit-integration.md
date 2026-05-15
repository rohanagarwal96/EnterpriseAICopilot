# SPEC-22: CopilotKit Integration — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scaffold the React 18 + Vite + TypeScript frontend, install and wire CopilotKit, and expose a JWT-protected `/api/copilotkit` backend route that streams LangGraph agent responses to the sidebar.

**Architecture:** CopilotKit sidebar sends requests to `POST /api/copilotkit`. The backend route validates the JWT via FastAPI's `CurrentUser` dependency (same pattern as `/api/chat`), sets a `ContextVar` with the authenticated user, then delegates to the CopilotKit SDK which calls a per-request agent factory that wraps `build_agent()`. If `sdk.handle(request)` does not exist on the installed SDK, fall back to `add_fastapi_endpoint` + a dedicated `CopilotKitAuthMiddleware`.

**Tech Stack:** React 18, Vite 4, TypeScript 5, Tailwind CSS, `@copilotkit/react-core`, `@copilotkit/react-ui`, Axios, Vitest + jsdom + @testing-library/react; FastAPI backend with `copilotkit` Python package, LangGraph.

---

## File Map

**Frontend — new files:**
- `frontend/package.json` — add CopilotKit, Axios, Tailwind, testing deps
- `frontend/vite.config.ts` — Vite + React plugin + Vitest (jsdom, globals, test env vars)
- `frontend/index.html` — Vite entry point
- `frontend/tailwind.config.js` — content paths
- `frontend/postcss.config.js` — Tailwind + autoprefixer
- `frontend/src/vite-env.d.ts` — type declarations for `VITE_API_BASE_URL`, `VITE_DEV_JWT_TOKEN`
- `frontend/src/index.css` — Tailwind directives + CopilotKit stylesheet import
- `frontend/src/main.tsx` — React root, `<CopilotKit>` provider
- `frontend/src/App.tsx` — app shell with `<CopilotSidebar>`
- `frontend/src/lib/api/client.ts` — Axios singleton with Bearer token
- `frontend/src/__tests__/setup.ts` — `@testing-library/jest-dom` import
- `frontend/src/__tests__/apiClient.test.ts` — unit tests for the API client
- `frontend/src/__tests__/App.test.tsx` — component test with CopilotKit mocked
- `frontend/.env.example` — `VITE_*` variable documentation
- `frontend/Dockerfile` — Node 20 Alpine dev server

**Backend — new files:**
- `backend/app/api/routes/copilotkit.py` — `_copilotkit_agent_factory`, `CopilotKitSDK`, route handler

**Backend — modified files:**
- `backend/requirements.txt` — add `copilotkit`
- `backend/app/main.py` — include `copilotkit.router` (or `add_fastapi_endpoint` fallback)

**Infrastructure — modified files:**
- `docker-compose.yml` — uncomment and populate `frontend` service
- `.env.example` — confirm `DEV_JWT_TOKEN` is documented (already present; add `VITE_*` note)

---

### Task 1: Create the spec branch

**Files:** (none — git only)

- [ ] **Step 1: Checkout main and pull**

```bash
git checkout main
git pull origin main
```

Expected: `Already up to date.`

- [ ] **Step 2: Create and checkout the spec branch**

```bash
git checkout -b spec/22-copilotkit-integration
```

Expected: `Switched to a new branch 'spec/22-copilotkit-integration'`

- [ ] **Step 3: Verify `frontend/.env.local` has VITE_DEV_JWT_TOKEN**

```bash
cat frontend/.env.local
```

Expected output must contain both lines:
```
VITE_API_BASE_URL=http://localhost:8000
VITE_DEV_JWT_TOKEN=eyJ...   ← non-empty JWT
```

If missing, run `python scripts/generate_dev_token.py`, create `frontend/.env.local`, and paste the output as `VITE_DEV_JWT_TOKEN=<token>`. This file is git-ignored and must not be committed.

---

### Task 2: Install frontend dependencies

**Files:** `frontend/package.json`

- [ ] **Step 1: Update package.json with all new dependencies**

Replace `frontend/package.json` with:

```json
{
  "name": "enterprise-ai-copilot-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "lint": "eslint src --ext ts,tsx --report-unused-disable-directives --max-warnings 0",
    "typecheck": "tsc --noEmit",
    "test": "vitest"
  },
  "dependencies": {
    "@copilotkit/react-core": "^1.0.0",
    "@copilotkit/react-ui": "^1.0.0",
    "axios": "^1.6.0",
    "react": "^18.2.0",
    "react-dom": "^18.2.0"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.0.0",
    "@testing-library/react": "^14.0.0",
    "@testing-library/user-event": "^14.0.0",
    "@types/node": "^20.0.0",
    "@types/react": "^18.2.0",
    "@types/react-dom": "^18.2.0",
    "@typescript-eslint/eslint-plugin": "^6.0.0",
    "@typescript-eslint/parser": "^6.0.0",
    "@vitejs/plugin-react": "^4.0.0",
    "autoprefixer": "^10.0.0",
    "eslint": "^8.45.0",
    "jsdom": "^24.0.0",
    "postcss": "^8.0.0",
    "prettier": "^3.0.0",
    "tailwindcss": "^3.4.0",
    "typescript": "^5.0.2",
    "vite": "^4.4.0",
    "vitest": "^0.34.0"
  }
}
```

- [ ] **Step 2: Install packages**

```bash
cd frontend
npm install
```

Expected: no errors, `node_modules/` populated with `@copilotkit/`, `axios/`, `tailwindcss/`, `@testing-library/`, etc.

---

### Task 3: Create Vite config and test setup

**Files:** `frontend/vite.config.ts`, `frontend/src/__tests__/setup.ts`

- [ ] **Step 1: Create `frontend/vite.config.ts`**

```typescript
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/__tests__/setup.ts'],
    env: {
      VITE_API_BASE_URL: 'http://test-backend',
      VITE_DEV_JWT_TOKEN: 'test-token',
    },
  },
});
```

Note: `vitest/config` (not `vite`) is used so the `test` property is typed.
The `test.env` block makes `import.meta.env.VITE_*` available to all test files without any per-test stubbing.

- [ ] **Step 2: Create `frontend/src/__tests__/setup.ts`**

```typescript
import '@testing-library/jest-dom';
```

- [ ] **Step 3: Verify vitest can find the setup file**

```bash
cd frontend
npm test -- --run --reporter=verbose 2>&1 | head -20
```

Expected: no crash, output shows "no test files found" or a vitest summary — not a config error.

---

### Task 4: Write failing API client test

**Files:** `frontend/src/__tests__/apiClient.test.ts`

- [ ] **Step 1: Create `frontend/src/__tests__/apiClient.test.ts`**

```typescript
import { describe, expect, it } from 'vitest';

// import.meta.env.VITE_* is set to test values by vite.config.ts test.env
import { apiClient } from '../lib/api/client';

describe('apiClient', (): void => {
  it('sets Authorization header from VITE_DEV_JWT_TOKEN', (): void => {
    const authHeader = apiClient.defaults.headers.common['Authorization'];
    expect(authHeader).toBe('Bearer test-token');
  });

  it('sets baseURL from VITE_API_BASE_URL', (): void => {
    expect(apiClient.defaults.baseURL).toBe('http://test-backend');
  });
});
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
cd frontend
npm test -- --run src/__tests__/apiClient.test.ts
```

Expected failure: `Error: Failed to resolve import "../lib/api/client"` — the module does not exist yet.

---

### Task 5: Implement the API client

**Files:** `frontend/src/lib/api/client.ts`

- [ ] **Step 1: Create `frontend/src/lib/api/client.ts`**

```typescript
import axios, { type AxiosInstance } from 'axios';

function createApiClient(): AxiosInstance {
  const instance = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL,
  });
  instance.defaults.headers.common['Authorization'] =
    `Bearer ${import.meta.env.VITE_DEV_JWT_TOKEN}`;
  return instance;
}

export const apiClient: AxiosInstance = createApiClient();
```

Using `instance.defaults.headers.common['Authorization']` makes the header testable at the instance level and ensures it is sent with every request method (GET, POST, etc.).

- [ ] **Step 2: Run test and confirm PASS**

```bash
cd frontend
npm test -- --run src/__tests__/apiClient.test.ts
```

Expected:
```
✓ src/__tests__/apiClient.test.ts (2)
  ✓ apiClient > sets Authorization header from VITE_DEV_JWT_TOKEN
  ✓ apiClient > sets baseURL from VITE_API_BASE_URL
```

---

### Task 6: Write failing App test

**Files:** `frontend/src/__tests__/App.test.tsx`

- [ ] **Step 1: Create `frontend/src/__tests__/App.test.tsx`**

```tsx
import { render, screen } from '@testing-library/react';
import { type ReactNode, type JSX } from 'react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';

vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({ children }: { children: ReactNode }): JSX.Element => <>{children}</>,
}));

vi.mock('@copilotkit/react-ui', () => ({
  CopilotSidebar: (): JSX.Element => <div data-testid="copilot-sidebar" />,
}));

describe('App', (): void => {
  it('renders without crashing', (): void => {
    render(<App />);
  });

  it('shows the CopilotKit sidebar', (): void => {
    render(<App />);
    expect(screen.getByTestId('copilot-sidebar')).toBeInTheDocument();
  });

  it('shows the Enterprise AI Copilot heading', (): void => {
    render(<App />);
    expect(
      screen.getByRole('heading', { name: 'Enterprise AI Copilot' })
    ).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
cd frontend
npm test -- --run src/__tests__/App.test.tsx
```

Expected failure: `Error: Failed to resolve import "../App"` — `App.tsx` does not exist yet.

---

### Task 7: Implement the frontend scaffold

**Files:** `frontend/index.html`, `frontend/tailwind.config.js`, `frontend/postcss.config.js`, `frontend/src/vite-env.d.ts`, `frontend/src/index.css`, `frontend/src/App.tsx`, `frontend/src/main.tsx`

- [ ] **Step 1: Create `frontend/index.html`**

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Enterprise AI Copilot</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 2: Create `frontend/tailwind.config.js`**

```js
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {},
  },
  plugins: [],
};
```

- [ ] **Step 3: Create `frontend/postcss.config.js`**

```js
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
```

- [ ] **Step 4: Create `frontend/src/vite-env.d.ts`**

```typescript
/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
  readonly VITE_DEV_JWT_TOKEN: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
```

- [ ] **Step 5: Create `frontend/src/index.css`**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@import '@copilotkit/react-ui/styles.css';
```

- [ ] **Step 6: Create `frontend/src/App.tsx`**

```tsx
import { CopilotSidebar } from '@copilotkit/react-ui';
import type { JSX } from 'react';

export default function App(): JSX.Element {
  return (
    <div className="flex h-screen">
      <main className="flex-1 overflow-auto p-4">
        <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
        {/* Feature panels added in SPEC-23, 24, 25 */}
      </main>
      <CopilotSidebar
        defaultOpen={true}
        instructions="You are an AI copilot for developers working on paperless-ngx."
        labels={{ title: 'Dev Copilot', placeholder: 'Ask about the codebase...' }}
      />
    </div>
  );
}
```

- [ ] **Step 7: Create `frontend/src/main.tsx`**

```tsx
import { CopilotKit } from '@copilotkit/react-core';
import type { JSX } from 'react';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

const runtimeUrl = `${import.meta.env.VITE_API_BASE_URL}/api/copilotkit`;
const token = import.meta.env.VITE_DEV_JWT_TOKEN;

function Root(): JSX.Element {
  return (
    <StrictMode>
      <CopilotKit runtimeUrl={runtimeUrl} headers={{ Authorization: `Bearer ${token}` }}>
        <App />
      </CopilotKit>
    </StrictMode>
  );
}

const rootEl = document.getElementById('root');
if (!rootEl) {
  throw new Error('Root element #root not found');
}
createRoot(rootEl).render(<Root />);
```

- [ ] **Step 8: Run App test and confirm PASS**

```bash
cd frontend
npm test -- --run src/__tests__/App.test.tsx
```

Expected:
```
✓ src/__tests__/App.test.tsx (3)
  ✓ App > renders without crashing
  ✓ App > shows the CopilotKit sidebar
  ✓ App > shows the Enterprise AI Copilot heading
```

- [ ] **Step 9: Run all frontend tests to confirm both suites pass**

```bash
cd frontend
npm test -- --run
```

Expected: 5 tests passing, 0 failing.

---

### Task 8: Typecheck, lint, and commit the frontend

**Files:** (fixes may touch any frontend file)

- [ ] **Step 1: Run typecheck**

```bash
cd frontend
npm run typecheck
```

Expected: no output (zero errors). Fix any errors before continuing.

Common issues to watch for:
- Missing explicit return types on functions (ESLint `explicit-function-return-type`)
- `import.meta.env` type errors → ensure `vite-env.d.ts` is in `src/` and included by tsconfig

- [ ] **Step 2: Run lint**

```bash
cd frontend
npm run lint
```

Expected: no output (zero warnings, zero errors). Fix any warnings before continuing.

Common issues:
- Arrow functions missing explicit return types → add `: JSX.Element` or `: void` annotations
- `no-unused-vars` on unused imports → remove them
- The `@import` in `index.css` should not be linted (CSS is not in lint scope)

- [ ] **Step 3: Commit the frontend work**

```bash
cd ..   # repo root
git add frontend/
git commit -m "[SPEC-22] scaffold React frontend with CopilotKit sidebar

- React 18 + Vite + TypeScript + Tailwind setup
- CopilotKit provider in main.tsx; CopilotSidebar in App.tsx
- Axios API client with Bearer token from VITE_DEV_JWT_TOKEN
- Vitest + jsdom + @testing-library/react; CopilotKit fully mocked in tests
- 5 unit tests passing

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

### Task 9: Add the `copilotkit` Python package

**Files:** `backend/requirements.txt`

- [ ] **Step 1: Add `copilotkit` to requirements.txt**

Open `backend/requirements.txt` and append:

```
copilotkit>=0.1.0
```

- [ ] **Step 2: Install into the backend virtualenv**

```bash
cd backend
pip install -r requirements.txt
```

Expected: `copilotkit` installed without errors.

- [ ] **Step 3: Inspect the installed SDK to find the correct request-handling method**

```bash
python -c "
from copilotkit import CopilotKitSDK
methods = [m for m in dir(CopilotKitSDK) if not m.startswith('_')]
print('CopilotKitSDK methods:', methods)
"
```

Look for `handle`, `process_request`, `arun`, or similar. Note the method name — you will use it in Task 10.

Also inspect `LangGraphAgent` to confirm the factory parameter name:
```bash
python -c "
from copilotkit import LangGraphAgent
import inspect
print(inspect.signature(LangGraphAgent.__init__))
"
```

Look for the parameter that accepts the agent factory (likely `agent`, `langgraph_agent`, or `graph`).

---

### Task 10: Create the backend CopilotKit route

**Files:** `backend/app/api/routes/copilotkit.py`, `backend/app/main.py`

This task has two paths depending on what you found in Task 9, Step 3.

#### Path A — `sdk.handle(request)` exists (preferred)

- [ ] **Step 1A: Create `backend/app/api/routes/copilotkit.py` (Path A)**

```python
"""CopilotKit protocol endpoint — JWT-protected via CurrentUser dependency."""
from contextvars import ContextVar
from uuid import uuid4

import structlog
from copilotkit import CopilotKitSDK, LangGraphAgent
from fastapi import APIRouter, Request
from fastapi.responses import Response
from langgraph.graph.state import CompiledStateGraph

from app.agent.core import build_agent
from app.api.deps import CurrentUser
from app.models.auth import UserContext

logger = structlog.get_logger()

router = APIRouter(tags=["copilotkit"])

# asyncio-task-local: set in route handler before SDK calls the factory
_request_user: ContextVar[UserContext | None] = ContextVar("request_user", default=None)


def _copilotkit_agent_factory(**_kwargs: object) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a LangGraph agent scoped to the authenticated user."""
    user = _request_user.get()
    if user is None:
        raise RuntimeError("_request_user ContextVar not set — auth dependency must run first")
    agent, _ = build_agent(
        session_id=str(uuid4()),
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="default",
        user_id=user.user_id,
    )
    return agent  # type: ignore[return-value]


sdk = CopilotKitSDK(
    agents=[LangGraphAgent(name="copilot", agent=_copilotkit_agent_factory)]
)
# NOTE: if LangGraphAgent uses a different parameter name (e.g. langgraph_agent=),
# update the kwarg above to match what you found in Task 9 Step 3.


@router.post("/copilotkit")
async def copilotkit_handler(
    request: Request,
    user: UserContext = CurrentUser,
) -> Response:
    """Accept CopilotKit protocol requests; stream LangGraph agent responses."""
    _request_user.set(user)
    # NOTE: Replace 'handle' with the actual method name you found in Task 9 Step 3.
    # Common alternatives: process_request, arun, aprocess_events
    return await sdk.handle(request)  # type: ignore[attr-defined,return-value]
```

#### Path B — `sdk.handle` does not exist (fallback using `add_fastapi_endpoint`)

If the SDK does not expose a request-handling method, use `add_fastapi_endpoint` and validate
JWT in a path-scoped middleware instead of via the `CurrentUser` dependency.

- [ ] **Step 1B: Create `backend/app/api/middleware/copilotkit_auth.py`**

```python
"""JWT auth middleware for /api/copilotkit — mirrors get_current_user logic."""
import structlog
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.api.routes.copilotkit import _request_user
from app.config import get_settings
from app.models.auth import UserContext

logger = structlog.get_logger()


class CopilotKitAuthMiddleware(BaseHTTPMiddleware):
    """Validate JWT and populate _request_user ContextVar for /api/copilotkit."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if not request.url.path.startswith("/api/copilotkit"):
            return await call_next(request)

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            logger.warning("copilotkit_auth_missing_token")
            return JSONResponse(
                {"error": "missing_token", "message": "Authorization header required"},
                status_code=401,
            )
        token = auth_header.removeprefix("Bearer ")
        s = get_settings()
        try:
            payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        except JWTError:
            logger.warning("copilotkit_auth_invalid_token")
            return JSONResponse(
                {"error": "invalid_token", "message": "Token could not be decoded"},
                status_code=401,
            )
        _request_user.set(
            UserContext(
                user_id=payload.get("sub", "unknown"),
                scopes=payload.get("scopes", []),
                raw_token=token,
            )
        )
        return await call_next(request)
```

- [ ] **Step 2B: Create `backend/app/api/routes/copilotkit.py` (Path B)**

```python
"""CopilotKit protocol endpoint — auth handled by CopilotKitAuthMiddleware."""
from contextvars import ContextVar
from uuid import uuid4

from copilotkit import CopilotKitSDK, LangGraphAgent
from langgraph.graph.state import CompiledStateGraph

from app.agent.core import build_agent
from app.models.auth import UserContext

# asyncio-task-local: set by CopilotKitAuthMiddleware before factory is called
_request_user: ContextVar[UserContext | None] = ContextVar("request_user", default=None)


def _copilotkit_agent_factory(**_kwargs: object) -> CompiledStateGraph:  # type: ignore[type-arg]
    """Build a LangGraph agent scoped to the authenticated user."""
    user = _request_user.get()
    if user is None:
        raise RuntimeError("_request_user ContextVar not set")
    agent, _ = build_agent(
        session_id=str(uuid4()),
        user_token=user.raw_token,
        user_scopes=user.scopes,
        mode="default",
        user_id=user.user_id,
    )
    return agent  # type: ignore[return-value]


sdk = CopilotKitSDK(
    agents=[LangGraphAgent(name="copilot", agent=_copilotkit_agent_factory)]
)
```

---

### Task 11: Update `backend/app/main.py`

**Files:** `backend/app/main.py`

- [ ] **Step 1: Open `backend/app/main.py` for editing**

Current content (for reference):
```python
from app.api.routes import admin, chat, docs_gen, health, nl_query
```

- [ ] **Step 2A (Path A) — Add the copilotkit router**

Add `copilotkit` to the imports and include its router:

```python
from app.api.routes import admin, chat, copilotkit, docs_gen, health, nl_query

# Inside create_app(), after existing include_router calls:
app.include_router(copilotkit.router, prefix="/api")
```

The full `create_app()` function after changes (Path A):

```python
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

    app.include_router(health.router)
    app.include_router(chat.router, prefix="/api")
    app.include_router(docs_gen.router, prefix="/api")
    app.include_router(nl_query.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(copilotkit.router, prefix="/api")   # ← new

    register_error_handlers(app)
    return app
```

- [ ] **Step 2B (Path B) — Use `add_fastapi_endpoint` and register middleware**

```python
from copilotkit.integrations.fastapi import add_fastapi_endpoint
from app.api.middleware.copilotkit_auth import CopilotKitAuthMiddleware
from app.api.routes.copilotkit import sdk

def create_app() -> FastAPI:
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
    app.add_middleware(CopilotKitAuthMiddleware)   # ← new

    app.include_router(health.router)
    app.include_router(chat.router, prefix="/api")
    app.include_router(docs_gen.router, prefix="/api")
    app.include_router(nl_query.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")

    register_error_handlers(app)
    add_fastapi_endpoint(app, sdk, "/api/copilotkit")   # ← new (after all middleware)
    return app
```

- [ ] **Step 3: Verify the backend still starts cleanly**

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Expected: `Application startup complete.` with no import errors. Stop with Ctrl+C.

- [ ] **Step 4: Verify `/api/copilotkit` returns 401 without a token**

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/copilotkit -X POST
```

Expected: `401`

- [ ] **Step 5: Commit backend work**

```bash
cd ..   # repo root
git add backend/
git commit -m "[SPEC-22] add /api/copilotkit backend route with JWT auth

- copilotkit Python package added to requirements.txt
- _copilotkit_agent_factory wraps build_agent(); returns CompiledStateGraph only
- ContextVar _request_user carries UserContext from auth dep to factory
- /api/copilotkit POST registered on FastAPI app
- /health still responds; existing tests unaffected

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

### Task 12: Frontend Dockerfile, env example, and docker-compose

**Files:** `frontend/Dockerfile`, `frontend/.env.example`, `docker-compose.yml`

- [ ] **Step 1: Create `frontend/Dockerfile`**

```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

- [ ] **Step 2: Create `frontend/.env.example`**

```bash
# Base URL of the FastAPI backend.
# In Docker: use http://localhost:8000 (host-side access from browser).
VITE_API_BASE_URL=http://localhost:8000

# Dev JWT token generated by: python scripts/generate_dev_token.py
# Copy this file to .env.local and paste the token output.
# Never commit .env.local — it is git-ignored.
VITE_DEV_JWT_TOKEN=<paste output of scripts/generate_dev_token.py>
```

- [ ] **Step 3: Update `docker-compose.yml` — uncomment and fill the frontend service**

Find the commented-out `frontend` block:
```yaml
  # frontend:                         # Dockerfile added in SPEC-22
  #   build: ./frontend
  #   ports:
  #     - "3000:3000"
  #   depends_on: [backend]
  #   networks: [copilot-net]
```

Replace it with:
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

`DEV_JWT_TOKEN` is already in `.env.example` (added in an earlier spec). Confirm it is set in `.env`.

- [ ] **Step 4: Commit infrastructure changes**

```bash
git add frontend/Dockerfile frontend/.env.example docker-compose.yml
git commit -m "[SPEC-22] add frontend Dockerfile and docker-compose service

- Node 20 Alpine Dockerfile; npm ci + dev server on port 3000
- frontend/.env.example documents VITE_API_BASE_URL and VITE_DEV_JWT_TOKEN
- docker-compose.yml: frontend service depends on backend healthcheck

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

### Task 13: Run pre-merge checks

**Files:** (no changes — verification only)

- [ ] **Step 1: Run the pre-merge check script**

```bash
./scripts/pre-merge-check.sh
```

Expected: all checks pass. Fix any failures before proceeding.

If the script fails on frontend tests:
```bash
cd frontend && npm test -- --run && npm run typecheck && npm run lint
```

If it fails on backend tests:
```bash
cd backend && pytest tests/ -v --cov=app --cov-report=term-missing
```

All existing backend tests (126 passing) must continue to pass.

- [ ] **Step 2: Manual smoke test — dev server**

Start the backend if not already running:
```bash
cd backend && uvicorn app.main:app --reload --port 8000 &
```

Start the frontend dev server:
```bash
cd frontend && npm run dev
```

Open `http://localhost:3000` in a browser.

Verify all acceptance criteria:
- [ ] Page loads without errors (check browser console)
- [ ] CopilotKit chat sidebar is visible on the right side of the screen
- [ ] Type "hello" in the sidebar and confirm a streamed response appears
- [ ] Open DevTools → Network → filter "copilotkit" → confirm the request has `Authorization: Bearer eyJ...` header
- [ ] `npm run typecheck` still passes with 0 errors
- [ ] `npm run lint` still passes with 0 warnings

Stop the dev server after the smoke test (Ctrl+C).

---

### Task 14: Merge to main and update README

**Files:** `README.md`

- [ ] **Step 1: Checkout main and merge**

```bash
git checkout main
git merge spec/22-copilotkit-integration
```

- [ ] **Step 2: Update Specs Status table in README.md**

Find the SPEC-22 row and change status from `⏳ Not Started` to `✅ Complete`:

```markdown
| SPEC-22 | CopilotKit Integration | spec/22-copilotkit-integration | ✅ Complete |
```

- [ ] **Step 3: Append to Changelog section**

```markdown
### SPEC-22 — CopilotKit Integration (merged: 2026-05-15)
- Scaffolded React 18 + Vite + TypeScript + Tailwind frontend in `frontend/`
- CopilotKit sidebar wired to FastAPI backend via `/api/copilotkit`
- JWT forwarded from `VITE_DEV_JWT_TOKEN` env var on every request
- Per-request LangGraph agent factory with ContextVar user context bridge
- Frontend Dockerfile and docker-compose `frontend` service added
- Tests: 5 frontend unit tests passing; 126 backend tests still passing
```

- [ ] **Step 4: Commit README update**

```bash
git add README.md
git commit -m "[SPEC-22] update README: mark complete, add changelog entry

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

- [ ] **Step 5: Push to remote**

```bash
git push origin main
```

---

## Self-Review Checklist (completed)

| Spec requirement | Covered by |
|---|---|
| React 18 + Vite + TypeScript scaffold | Tasks 2–8 |
| Tailwind CSS | Tasks 3, 7 |
| CopilotKit provider + sidebar | Task 7 (main.tsx, App.tsx) |
| JWT in every API request | Task 5 (apiClient), Task 7 (main.tsx CopilotKit headers) |
| `VITE_API_BASE_URL` + `VITE_DEV_JWT_TOKEN` env vars | Tasks 3, 7, 12 |
| Backend `/api/copilotkit` route | Tasks 10–11 |
| `copilotkit` Python package | Task 9 |
| `copilotkit` router in main.py | Task 11 |
| Frontend Dockerfile | Task 12 |
| `docker-compose up -d frontend` works | Task 12 |
| `npm run typecheck` passes | Task 8 |
| `npm run lint` passes | Task 8 |
| Manual smoke test: "hello" → streamed response | Task 13 |
| Authorization header in Network tab | Task 13 |
| README update | Task 14 |
| SDK method name unknown → inspection step | Task 9 Step 3 |
| Path B (add_fastapi_endpoint fallback) documented | Task 10, 11 |
