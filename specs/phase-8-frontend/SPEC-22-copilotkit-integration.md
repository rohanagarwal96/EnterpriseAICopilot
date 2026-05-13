# SPEC-22: CopilotKit Integration

## Goal
Scaffold the React frontend and wire CopilotKit to the FastAPI backend. This
spec produces a running React application with a functional CopilotKit chat
sidebar that streams responses from the LangChain agent. All subsequent
frontend specs build on top of this foundation.

## Dependencies
- SPEC-07 (FastAPI backend running)
- SPEC-08 (chat endpoint streaming SSE)
- SPEC-16 (JWT auth — frontend must send Bearer token)

## Scope
- React 18 + Vite + TypeScript project scaffold in `frontend/`
- Tailwind CSS configuration
- CopilotKit runtime and chat sidebar component
- JWT token management: read from `VITE_DEV_JWT_TOKEN` env var, attach to all API requests
- Axios or fetch wrapper that adds `Authorization: Bearer <token>` header
- Basic app shell with sidebar layout
- Environment variable: `VITE_API_BASE_URL` pointing to backend
- Dockerfile and docker-compose entry for the frontend

## Out of Scope
- Code editor UI (SPEC-23)
- Documentation generation UI (SPEC-24)
- NL query UI (SPEC-25)
- Login/logout flows (no auth UI needed — JWT is hardcoded for dev)

## Acceptance Criteria
1. `docker-compose up -d frontend` starts the React dev server on port 3000
2. `http://localhost:3000` loads without errors
3. CopilotKit chat sidebar is visible and functional
4. Typing "hello" in the chat sidebar produces a streamed response from the agent
5. Every API request includes `Authorization: Bearer <token>` header (verifiable in browser Network tab)
6. `npm run typecheck` passes with no errors
7. `npm run lint` passes with no errors

## Technical Design

### Project Setup
```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
npm install @copilotkit/react-core @copilotkit/react-ui
npm install axios tailwindcss @tailwindcss/forms
npx tailwindcss init
```

### Environment Variables (frontend/.env.local)
```
VITE_API_BASE_URL=http://localhost:8000
VITE_DEV_JWT_TOKEN=<paste output of scripts/generate_dev_token.py>
```

### API Client (src/lib/api/client.ts)
```typescript
import axios from 'axios';

const token = import.meta.env.VITE_DEV_JWT_TOKEN;

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
  },
});
```

### CopilotKit Setup (src/main.tsx)
```tsx
import { CopilotKit } from '@copilotkit/react-core';
import { CopilotSidebar } from '@copilotkit/react-ui';
import '@copilotkit/react-ui/styles.css';

const RUNTIME_URL = `${import.meta.env.VITE_API_BASE_URL}/api/copilotkit`;

function App() {
  return (
    <CopilotKit runtimeUrl={RUNTIME_URL} headers={{
      Authorization: `Bearer ${import.meta.env.VITE_DEV_JWT_TOKEN}`
    }}>
      <div className="flex h-screen">
        <main className="flex-1 overflow-auto p-4">
          {/* Feature panels added in SPEC-23, 24, 25 */}
          <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
        </main>
        <CopilotSidebar
          defaultOpen={true}
          instructions="You are an AI copilot for developers working on paperless-ngx."
          labels={{ title: "Dev Copilot", placeholder: "Ask about the codebase..." }}
        />
      </div>
    </CopilotKit>
  );
}
```

### CopilotKit Backend Route
CopilotKit requires a `/api/copilotkit` endpoint on the backend. Add this route
to the FastAPI app that translates CopilotKit's request format to the LangChain
agent invocation:

```python
# backend/app/api/routes/copilotkit.py
from copilotkit.integrations.fastapi import add_fastapi_endpoint
from copilotkit import CopilotKitSDK, LangGraphAgent

sdk = CopilotKitSDK(agents=[
    LangGraphAgent(name="copilot", agent=build_agent)
])

add_fastapi_endpoint(app, sdk, "/api/copilotkit")
```

### Dockerfile (frontend)
```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json .
RUN npm ci
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

## Test Plan

`frontend/src/__tests__/App.test.tsx`:
- Assert app renders without crashing
- Assert CopilotSidebar is present in the DOM
- Assert API client includes Authorization header

`frontend/src/__tests__/apiClient.test.ts`:
- Assert Authorization header is set from env var
- Assert baseURL is set from env var

## Files Created / Modified
```
frontend/
├── src/
│   ├── main.tsx                    (new)
│   ├── App.tsx                     (new)
│   ├── lib/
│   │   └── api/
│   │       └── client.ts           (new)
│   └── __tests__/
│       ├── App.test.tsx            (new)
│       └── apiClient.test.ts       (new)
├── package.json                    (new)
├── tsconfig.json                   (updated)
├── vite.config.ts                  (new)
├── tailwind.config.js              (new)
├── index.html                      (new)
├── .env.example                    (new — VITE_* vars)
└── Dockerfile                      (new)
backend/
└── app/
    └── api/
        └── routes/
            └── copilotkit.py       (new)
docker-compose.yml                  (updated — frontend service)
```
