# SPEC-23: Inline Code Suggestion UI — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `CodeEditorPanel` to the frontend inside a 3-tab layout, wiring CopilotKit's readable/action hooks and a direct SSE streaming call to `/api/chat` with `mode: "code"`.

**Architecture:** `App.tsx` gains a `Tab` state and inline tab bar (Code Editor / Doc Generator / NL Query), with Doc Generator and NL Query as placeholders until SPEC-24/25. `CodeEditorPanel` is self-contained: it exposes editor content via `useCopilotReadable`, registers a `suggestCodeImprovement` action via `useCopilotAction`, and sends direct SSE requests via a new `streamChat` utility. Attribution tags parse `file:line` patterns from suggestion text.

**Tech Stack:** React 18, TypeScript 5 strict, Vite, Tailwind CSS, `@copilotkit/react-core` v1.57.1, Vitest + jsdom + `@testing-library/react`, native `fetch` + `ReadableStream` for SSE.

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `frontend/src/lib/api/streamChat.ts` | **Create** | `ChatPayload` type + `streamChat()` SSE utility |
| `frontend/src/components/code-editor/AttributionTag.tsx` | **Create** | `extractAttributions()` regex + `AttributionTag` component |
| `frontend/src/components/code-editor/CodeEditorPanel.tsx` | **Create** | Self-contained editor panel with all state and hooks |
| `frontend/src/components/code-editor/index.ts` | **Create** | Re-exports for the code-editor module |
| `frontend/src/App.tsx` | **Modify** | Add `Tab` type, tab bar, panel switching, `useState` import |
| `frontend/src/__tests__/streamChat.test.ts` | **Create** | Unit tests for SSE parsing |
| `frontend/src/__tests__/AttributionTag.test.tsx` | **Create** | Unit tests for regex + component |
| `frontend/src/__tests__/CodeEditorPanel.test.tsx` | **Create** | Component tests with mocked hooks and `streamChat` |
| `frontend/src/__tests__/App.test.tsx` | **Modify** | Add `CodeEditorPanel` mock + tab bar tests |

---

### Task 1: Create the spec branch

**Files:** (git only)

- [ ] **Step 1: Checkout main and pull**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main && git pull origin main
```

- [ ] **Step 2: Create spec branch**

```bash
git checkout -b spec/23-code-suggestion-ui
```

Expected: `Switched to a new branch 'spec/23-code-suggestion-ui'`

---

### Task 2: TDD — `streamChat` SSE utility

**Files:**
- Create: `frontend/src/__tests__/streamChat.test.ts`
- Create: `frontend/src/lib/api/streamChat.ts`

- [ ] **Step 1: Write the failing test**

Create `frontend/src/__tests__/streamChat.test.ts`:

```typescript
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { streamChat, type ChatPayload } from '../lib/api/streamChat';

function makeStream(lines: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller): void {
      for (const line of lines) {
        controller.enqueue(encoder.encode(line + '\n'));
      }
      controller.close();
    },
  });
}

const payload: ChatPayload = {
  message: 'review this',
  session_id: 'sess-1',
  mode: 'code',
};

describe('streamChat', (): void => {
  beforeEach((): void => {
    vi.restoreAllMocks();
  });

  it('calls onChunk for each data line', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: hello', 'data: world', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['hello', 'world']);
  });

  it('ignores [DONE] sentinel', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: text', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['text']);
  });

  it('ignores [ERROR] lines', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: [ERROR] bad', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual([]);
  });

  it('ignores empty data lines', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: ', 'data: real', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['real']);
  });

  it('throws when fetch rejects (e.g. abort)', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('Aborted', 'AbortError')));
    await expect(streamChat(payload, vi.fn())).rejects.toThrow('Aborted');
  });

  it('sends Authorization header', async (): Promise<void> => {
    const mockFetch = vi.fn().mockResolvedValue({ ok: true, body: makeStream(['data: [DONE]']) });
    vi.stubGlobal('fetch', mockFetch);
    await streamChat(payload, vi.fn());
    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect((init.headers as Record<string, string>)['Authorization']).toBe('Bearer test-token');
  });
}); 
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
cd frontend
npm test -- --run src/__tests__/streamChat.test.ts
```

Expected: `Error: Failed to resolve import "../lib/api/streamChat"`

- [ ] **Step 3: Create `frontend/src/lib/api/streamChat.ts`**

```typescript
export interface ChatPayload {
  message: string;
  session_id: string;
  mode: 'default' | 'code' | 'docs' | 'query';
  context?: {
    current_file_path: string;
    current_file_content: string;
    cursor_line: number;
  };
}

export async function streamChat(
  payload: ChatPayload,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  const token = import.meta.env.VITE_DEV_JWT_TOKEN;
  const url = `${import.meta.env.VITE_API_BASE_URL}/api/chat`;

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.body) return;

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() ?? '';

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const text = line.slice(6); // strip 'data: '
      if (!text || text === '[DONE]' || text.startsWith('[ERROR]')) continue;
      onChunk(text);
    }
  }
}
```

- [ ] **Step 4: Run and confirm PASS**

```bash
npm test -- --run src/__tests__/streamChat.test.ts
```

Expected:
```
✓ src/__tests__/streamChat.test.ts (6)
  ✓ streamChat > calls onChunk for each data line
  ✓ streamChat > ignores [DONE] sentinel
  ✓ streamChat > ignores [ERROR] lines
  ✓ streamChat > ignores empty data lines
  ✓ streamChat > throws when fetch rejects (e.g. abort)
  ✓ streamChat > sends Authorization header
```

---

### Task 3: TDD — `AttributionTag` component + `extractAttributions`

**Files:**
- Create: `frontend/src/__tests__/AttributionTag.test.tsx`
- Create: `frontend/src/components/code-editor/AttributionTag.tsx`
- Create: `frontend/src/components/code-editor/index.ts`

- [ ] **Step 1: Write the failing test**

Create `frontend/src/__tests__/AttributionTag.test.tsx`:

```tsx
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AttributionTag, extractAttributions } from '../components/code-editor/AttributionTag';

describe('extractAttributions', (): void => {
  it('extracts a single file:line reference', (): void => {
    expect(extractAttributions('See src/paperless/consumer.py:42-89 for details'))
      .toEqual(['src/paperless/consumer.py:42-89']);
  });

  it('extracts multiple references', (): void => {
    expect(extractAttributions('models.py:10 and views.py:20-30'))
      .toEqual(['models.py:10', 'views.py:20-30']);
  });

  it('returns empty array when no references present', (): void => {
    expect(extractAttributions('no references here')).toEqual([]);
  });
});

describe('AttributionTag', (): void => {
  it('renders the source string', (): void => {
    render(<AttributionTag source="src/paperless/consumer.py:42" />);
    expect(screen.getByText('src/paperless/consumer.py:42')).toBeInTheDocument();
  });

  it('renders as a span', (): void => {
    const { container } = render(<AttributionTag source="foo.py:1" />);
    expect(container.querySelector('span')).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
npm test -- --run src/__tests__/AttributionTag.test.tsx
```

Expected: `Error: Failed to resolve import "../components/code-editor/AttributionTag"`

- [ ] **Step 3: Create `frontend/src/components/code-editor/AttributionTag.tsx`**

```tsx
import type { JSX } from 'react';

const ATTRIBUTION_RE = /([a-zA-Z0-9/_.-]+\.[a-zA-Z]+:\d+(?:-\d+)?)/g;

export function extractAttributions(text: string): string[] {
  return [...text.matchAll(ATTRIBUTION_RE)].map((m) => m[1]);
}

export function AttributionTag({ source }: { source: string }): JSX.Element {
  return (
    <span className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded font-mono">
      {source}
    </span>
  );
}
```

- [ ] **Step 4: Create `frontend/src/components/code-editor/index.ts`**

```typescript
export { CodeEditorPanel } from './CodeEditorPanel';
export { AttributionTag, extractAttributions } from './AttributionTag';
```

Note: `CodeEditorPanel` doesn't exist yet — Vitest won't fail on the export unless it's actually imported. This file will be valid once Task 4 creates `CodeEditorPanel.tsx`.

- [ ] **Step 5: Run and confirm PASS**

```bash
npm test -- --run src/__tests__/AttributionTag.test.tsx
```

Expected:
```
✓ src/__tests__/AttributionTag.test.tsx (5)
  ✓ extractAttributions > extracts a single file:line reference
  ✓ extractAttributions > extracts multiple references
  ✓ extractAttributions > returns empty array when no references present
  ✓ AttributionTag > renders the source string
  ✓ AttributionTag > renders as a span
```

---

### Task 4: TDD — `CodeEditorPanel` component

**Files:**
- Create: `frontend/src/__tests__/CodeEditorPanel.test.tsx`
- Create: `frontend/src/components/code-editor/CodeEditorPanel.tsx`

- [ ] **Step 1: Write the failing test**

Create `frontend/src/__tests__/CodeEditorPanel.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach, type Mock } from 'vitest';

// Capture useCopilotAction handler so tests can trigger it directly
let capturedActionHandler: ((args: { suggestion: string }) => Promise<void>) | undefined;

vi.mock('@copilotkit/react-core', () => ({
  useCopilotReadable: vi.fn(),
  useCopilotAction: vi.fn((config: {
    name: string;
    handler: (args: { suggestion: string }) => Promise<void>;
  }): void => {
    capturedActionHandler = config.handler;
  }),
}));

vi.mock('../lib/api/streamChat', () => ({
  streamChat: vi.fn(),
}));

import { CodeEditorPanel } from '../components/code-editor/CodeEditorPanel';
import { streamChat } from '../lib/api/streamChat';

describe('CodeEditorPanel', (): void => {
  beforeEach((): void => {
    capturedActionHandler = undefined;
    vi.clearAllMocks();
  });

  it('renders file path input', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByPlaceholderText(/file path/i)).toBeInTheDocument();
  });

  it('renders code textarea', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByPlaceholderText(/paste code here/i)).toBeInTheDocument();
  });

  it('Get Suggestions button is disabled when code textarea is empty', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByRole('button', { name: /get suggestions/i })).toBeDisabled();
  });

  it('Get Suggestions button enables after typing code', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<CodeEditorPanel />);
    await user.type(screen.getByPlaceholderText(/paste code here/i), 'def foo(): pass');
    expect(screen.getByRole('button', { name: /get suggestions/i })).toBeEnabled();
  });

  it('calls streamChat with mode "code" and file context when clicked', async (): Promise<void> => {
    const user = userEvent.setup();
    (streamChat as Mock).mockResolvedValue(undefined);
    render(<CodeEditorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.type(screen.getByPlaceholderText(/paste code here/i), 'def foo(): pass');
    await user.click(screen.getByRole('button', { name: /get suggestions/i }));
    expect(streamChat).toHaveBeenCalledWith(
      expect.objectContaining({
        mode: 'code',
        context: expect.objectContaining({ current_file_path: 'src/foo.py' }),
      }),
      expect.any(Function),
    );
  });

  it('suggestion panel is hidden initially', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.queryByRole('heading', { name: /suggestion/i })).not.toBeInTheDocument();
  });

  it('suggestion panel appears when useCopilotAction handler is triggered', async (): Promise<void> => {
    render(<CodeEditorPanel />);
    await capturedActionHandler?.({ suggestion: 'Use a list comprehension' });
    await waitFor((): void => {
      expect(screen.getByText('Use a list comprehension')).toBeInTheDocument();
    });
  });

  it('renders AttributionTag for file:line patterns in suggestion', async (): Promise<void> => {
    render(<CodeEditorPanel />);
    await capturedActionHandler?.({ suggestion: 'See src/foo.py:10 for reference' });
    await waitFor((): void => {
      expect(screen.getByText('src/foo.py:10')).toBeInTheDocument();
    });
  });
});
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
npm test -- --run src/__tests__/CodeEditorPanel.test.tsx
```

Expected: `Error: Failed to resolve import "../components/code-editor/CodeEditorPanel"`

- [ ] **Step 3: Create `frontend/src/components/code-editor/CodeEditorPanel.tsx`**

```tsx
import { useCopilotAction, useCopilotReadable } from '@copilotkit/react-core';
import type { JSX } from 'react';
import { useRef, useState } from 'react';
import { streamChat } from '../../lib/api/streamChat';
import { AttributionTag, extractAttributions } from './AttributionTag';

export function CodeEditorPanel(): JSX.Element {
  const sessionId = useRef<string>(crypto.randomUUID());

  const [filePath, setFilePath] = useState<string>('');
  const [code, setCode] = useState<string>('');
  const [suggestion, setSuggestion] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useCopilotReadable({
    description: 'The code currently open in the editor',
    value: { filePath, code, cursorLine: 0 },
  });

  useCopilotAction({
    name: 'suggestCodeImprovement',
    description: 'Get code suggestions based on the current file',
    parameters: [
      { name: 'suggestion', type: 'string', description: 'The code suggestion' },
    ],
    handler: async ({ suggestion: s }: { suggestion: string }): Promise<void> => {
      setSuggestion(s);
    },
  });

  async function handleGetSuggestions(): Promise<void> {
    if (!code.trim()) return;
    setLoading(true);
    setError(null);
    setSuggestion('');
    try {
      await streamChat(
        {
          message: `Review this code and suggest improvements:\n\n${code}`,
          session_id: sessionId.current,
          mode: 'code',
          context: {
            current_file_path: filePath,
            current_file_content: code.slice(0, 2000),
            cursor_line: 0,
          },
        },
        (chunk) => setSuggestion((prev) => prev + chunk),
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Request failed');
    } finally {
      setLoading(false);
    }
  }

  const attributions = suggestion ? extractAttributions(suggestion) : [];

  return (
    <div className="flex flex-col h-full gap-4 p-4">
      <input
        type="text"
        placeholder="File path (e.g. src/paperless/consumer.py)"
        value={filePath}
        onChange={(e) => setFilePath(e.target.value)}
        className="border rounded px-3 py-2 text-sm font-mono"
      />
      <textarea
        value={code}
        onChange={(e) => setCode(e.target.value)}
        className="flex-1 border rounded p-3 font-mono text-sm resize-none min-h-40"
        placeholder="Paste code here..."
      />
      <button
        onClick={handleGetSuggestions}
        disabled={loading || !code.trim()}
        className="self-start px-4 py-2 bg-blue-600 text-white text-sm rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        type="button"
      >
        {loading ? 'Loading…' : 'Get Suggestions'}
      </button>
      {error && <p className="text-red-600 text-sm">{error}</p>}
      {suggestion && (
        <div className="border-t pt-4">
          <h3 className="font-semibold mb-2">Suggestion</h3>
          {attributions.length > 0 && (
            <div className="flex flex-wrap gap-1 mb-2">
              {attributions.map((src) => (
                <AttributionTag key={src} source={src} />
              ))}
            </div>
          )}
          <pre className="bg-gray-50 p-3 rounded text-sm overflow-auto whitespace-pre-wrap">
            {suggestion}
          </pre>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Run and confirm PASS**

```bash
npm test -- --run src/__tests__/CodeEditorPanel.test.tsx
```

Expected:
```
✓ src/__tests__/CodeEditorPanel.test.tsx (8)
  ✓ CodeEditorPanel > renders file path input
  ✓ CodeEditorPanel > renders code textarea
  ✓ CodeEditorPanel > Get Suggestions button is disabled when code textarea is empty
  ✓ CodeEditorPanel > Get Suggestions button enables after typing code
  ✓ CodeEditorPanel > calls streamChat with mode "code" and file context when clicked
  ✓ CodeEditorPanel > suggestion panel is hidden initially
  ✓ CodeEditorPanel > suggestion panel appears when useCopilotAction handler is triggered
  ✓ CodeEditorPanel > renders AttributionTag for file:line patterns in suggestion
```

---

### Task 5: Update `App.tsx` with tab bar and update `App.test.tsx`

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/__tests__/App.test.tsx`

- [ ] **Step 1: Replace `frontend/src/App.tsx`**

```tsx
import { CopilotSidebar } from '@copilotkit/react-ui';
import { useState } from 'react';
import type { JSX } from 'react';
import { CodeEditorPanel } from './components/code-editor';

type Tab = 'code' | 'docs' | 'query';

const TAB_LABELS: Record<Tab, string> = {
  code: 'Code Editor',
  docs: 'Doc Generator',
  query: 'NL Query',
};

export default function App(): JSX.Element {
  const [activeTab, setActiveTab] = useState<Tab>('code');

  return (
    <div className="flex h-screen">
      <main className="flex flex-col flex-1 overflow-hidden">
        <div className="px-4 py-3 border-b">
          <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
        </div>
        <nav className="flex border-b" aria-label="Feature tabs">
          {(['code', 'docs', 'query'] as Tab[]).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setActiveTab(tab)}
              aria-selected={activeTab === tab}
              className={`px-4 py-2 text-sm font-medium ${
                activeTab === tab
                  ? 'border-b-2 border-blue-600 text-blue-600'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {TAB_LABELS[tab]}
            </button>
          ))}
        </nav>
        <div className="flex-1 overflow-auto">
          {activeTab === 'code' && <CodeEditorPanel />}
          {activeTab === 'docs' && (
            <div className="p-4 text-sm text-gray-400">Doc Generator coming soon (SPEC-24)</div>
          )}
          {activeTab === 'query' && (
            <div className="p-4 text-sm text-gray-400">NL Query coming soon (SPEC-25)</div>
          )}
        </div>
      </main>
      <CopilotSidebar
        defaultOpen={true}
        instructions="You are an AI copilot for developers working on paperless-ngx. You have access to the current code open in the editor."
        labels={{ title: 'Dev Copilot', placeholder: 'Ask about the codebase...' }}
      />
    </div>
  );
}
```

- [ ] **Step 2: Replace `frontend/src/__tests__/App.test.tsx`**

The existing 3 tests are preserved; 4 new tab tests are added. `CodeEditorPanel` is mocked so App tests stay focused on navigation logic only.

```tsx
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { type ReactNode, type JSX } from 'react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';

vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({ children }: { children: ReactNode }): JSX.Element => <>{children}</>,
}));

vi.mock('@copilotkit/react-ui', () => ({
  CopilotSidebar: (): JSX.Element => <div data-testid="copilot-sidebar" />,
}));

vi.mock('../components/code-editor', () => ({
  CodeEditorPanel: (): JSX.Element => <div data-testid="code-editor-panel" />,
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
    expect(screen.getByRole('heading', { name: 'Enterprise AI Copilot' })).toBeInTheDocument();
  });

  it('shows Code Editor panel by default', (): void => {
    render(<App />);
    expect(screen.getByTestId('code-editor-panel')).toBeInTheDocument();
  });

  it('shows all three tab buttons', (): void => {
    render(<App />);
    expect(screen.getByRole('button', { name: 'Code Editor' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Doc Generator' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'NL Query' })).toBeInTheDocument();
  });

  it('switches to Doc Generator placeholder on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Doc Generator' }));
    expect(screen.getByText(/Doc Generator coming soon/)).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });

  it('switches to NL Query placeholder on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'NL Query' }));
    expect(screen.getByText(/NL Query coming soon/)).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });
});
```

- [ ] **Step 3: Run all tests and confirm PASS**

```bash
cd frontend
npm test -- --run
```

Expected: all tests passing. Count should be previous 5 + new 19 = 24 total (6 streamChat + 5 AttributionTag + 8 CodeEditorPanel + 7 App - 3 old App + 7 new App = wait let me recount):
- `streamChat.test.ts`: 6 tests
- `AttributionTag.test.tsx`: 5 tests
- `CodeEditorPanel.test.tsx`: 8 tests
- `App.test.tsx`: 7 tests (3 original + 4 new)

Total: **26 tests, 0 failing.**

---

### Task 6: Typecheck, lint, and commit

**Files:** (fixes may touch any frontend file)

- [ ] **Step 1: Run typecheck**

```bash
cd frontend
npm run typecheck
```

Expected: no output (zero errors).

Common issues to watch for:
- `useState` needs `import { useState } from 'react'` in App.tsx
- Arrow function callbacks in JSX (`(e) => setFilePath(e.target.value)`) — `explicit-function-return-type` rule applies to named functions but generally not to inline JSX callbacks; if lint warns, add `: void` to the callback
- `type Tab` used before `useState<Tab>` — ensure `type Tab` is declared before the component function

- [ ] **Step 2: Run lint**

```bash
cd frontend
npm run lint
```

Expected: no output (zero warnings, zero errors — `--max-warnings 0` is set).

Common issues:
- `handleGetSuggestions` — declared with `async function` inside the component, needs explicit return type `: Promise<void>` (already in the code above)
- Any inline arrow function passed as a prop that isn't inferred — add explicit return type if lint warns
- `noUnusedLocals` — ensure all imports are actually used

- [ ] **Step 3: Commit**

```bash
cd ..
git add frontend/src/
git commit -m "[SPEC-23] add inline code suggestion UI with 3-tab layout

- 3-tab bar in App.tsx (Code Editor live; Doc Generator + NL Query placeholders)
- CodeEditorPanel: file path input, code textarea, Get Suggestions button
- useCopilotReadable exposes editor content to CopilotKit sidebar
- useCopilotAction handler receives suggestions from sidebar
- streamChat utility: fetch + ReadableStream SSE parsing
- AttributionTag: file:line regex + blue badge component
- 26 frontend unit tests passing

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

### Task 7: Pre-merge checks and smoke test

**Files:** (no changes — verification only)

- [ ] **Step 1: Run full frontend test suite**

```bash
cd frontend
npm test -- --run && npm run typecheck && npm run lint
```

Expected: 26 tests passing, typecheck clean, lint clean.

- [ ] **Step 2: Manual smoke test**

Start backend (if not running):
```bash
cd backend && uvicorn app.main:app --reload --port 8000
```

Start frontend dev server:
```bash
cd frontend && npm run dev
```

Open `http://localhost:3000` and verify all acceptance criteria:
- [ ] Three tabs visible: "Code Editor", "Doc Generator", "NL Query"
- [ ] "Code Editor" tab is active by default; panel renders with file path input and textarea
- [ ] Clicking "Doc Generator" shows placeholder text; clicking back to "Code Editor" restores the panel
- [ ] Paste `def greet(name): return f"Hello {name}"` in the textarea; type `src/example.py` in file path
- [ ] Type "what does this function do?" in the sidebar → response references the function
- [ ] Click "Get Suggestions" → loading state shown → suggestion appears in panel
- [ ] If backend returns text like `consumer.py:42`, a blue attribution badge renders

---

### Task 8: Merge to main and update README

**Files:** `README.md`

- [ ] **Step 1: Checkout main and merge**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git merge spec/23-code-suggestion-ui
```

- [ ] **Step 2: Update Specs Status table in README.md**

Change SPEC-23 row status to `✅ Complete`:
```markdown
| SPEC-23 | Inline Code Suggestion UI | spec/23-code-suggestion-ui | ✅ Complete |
```

- [ ] **Step 3: Append to Changelog section**

```markdown
### SPEC-23 — Inline Code Suggestion UI (merged: 2026-05-15)
- 3-tab layout (Code Editor / Doc Generator / NL Query) in App.tsx
- CodeEditorPanel: file path input + code textarea + Get Suggestions button
- useCopilotReadable exposes editor state to CopilotKit sidebar chat
- useCopilotAction("suggestCodeImprovement") handles sidebar-triggered suggestions
- streamChat utility: native fetch + ReadableStream SSE parsing
- AttributionTag extracts and renders file:line references as blue badges
- Tests: 26 frontend unit tests passing
```

- [ ] **Step 4: Commit README**

```bash
git add README.md
git commit -m "[SPEC-23] update README: mark complete, add changelog entry

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Self-Review

| Spec requirement | Covered by |
|---|---|
| `CodeEditorPanel` renders with file path input and textarea | Task 4 (tests + impl) |
| Typing updates `useCopilotReadable` | Task 4 (`useCopilotReadable` call in component) |
| Sidebar response references typed code | Task 7 smoke test AC |
| "Get Suggestions" sends `mode: "code"` + context | Task 4 (test: `calls streamChat with mode "code"`) |
| Suggestions displayed with `file:line` attributions | Task 3 + Task 4 (AttributionTag rendered from suggestion) |
| `npm run typecheck` passes | Task 6 |
| `npm run lint` passes | Task 6 |
| 3-tab bar with placeholders | Task 5 |
| App.test.tsx updated to not break | Task 5 (CodeEditorPanel mocked, 7 App tests) |
| `streamChat` tested independently | Task 2 (6 tests) |
| `extractAttributions` tested independently | Task 3 (3 tests) |
| `index.ts` re-exports | Task 3 |
| Merge + README | Task 8 |
