# SPEC-23 Design: Inline Code Suggestion UI

**Date:** 2026-05-15
**Spec:** SPEC-23 — Inline Code Suggestion UI
**Status:** Approved, ready for implementation

---

## Goal

Build the code editor panel where developers paste or type code, ask the copilot for suggestions, and see context-aware completions grounded in the paperless-ngx codebase. The panel is added as the first tab in a 3-tab layout that SPEC-24 and SPEC-25 will complete.

---

## Architecture

```
App.tsx
  ├── useState<Tab>('code')          ← active tab ('code' | 'docs' | 'query')
  ├── Inline tab bar UI              → [ Code Editor ] [ Doc Generator ] [ NL Query ]
  └── Active panel
        ├── CodeEditorPanel          (SPEC-23, live)
        ├── <div placeholder>        (SPEC-24 — "Doc Generator coming soon")
        └── <div placeholder>        (SPEC-25 — "NL Query coming soon")

CodeEditorPanel
  ├── useCopilotReadable({ filePath, code, cursorLine })  ← sidebar sees editor content
  ├── useCopilotAction("suggestCodeImprovement")          ← sidebar can set suggestion
  ├── sessionId = useRef(crypto.randomUUID())             ← stable per mount
  ├── state: filePath, code, suggestion, loading, error
  ├── "Get Suggestions" → streamChat(payload, onChunk)   ← SSE streaming
  └── suggestion text → AttributionTag regex             ← file:line badges

src/lib/api/streamChat.ts
  └── fetch + ReadableStream reader, calls onChunk per content chunk

AttributionTag.tsx
  └── renders one file:line reference as a blue badge span
```

**Two suggestion flows, same destination:**
1. User types code → `useCopilotReadable` exposes content to sidebar → sidebar responds → `useCopilotAction` handler sets `suggestion` state
2. User clicks "Get Suggestions" → `streamChat` POSTs to `/api/chat` with `mode: 'code'` → chunks appended to `suggestion` state progressively

Both flows write to the same `suggestion` string, so the panel always shows the latest result.

**No `react-syntax-highlighter`** — not installed, and the spec says "textarea is sufficient for testing purposes." Plain `<textarea>` satisfies all acceptance criteria.

---

## Files Created / Modified

**New frontend files:**
- `frontend/src/lib/api/streamChat.ts` — SSE streaming utility
- `frontend/src/components/code-editor/CodeEditorPanel.tsx` — main panel
- `frontend/src/components/code-editor/AttributionTag.tsx` — file:line badge
- `frontend/src/components/code-editor/index.ts` — re-exports
- `frontend/src/__tests__/CodeEditorPanel.test.tsx` — component tests
- `frontend/src/__tests__/streamChat.test.ts` — SSE utility tests

**Modified frontend files:**
- `frontend/src/App.tsx` — 3-tab bar + active panel switching

---

## Component Details

### `src/lib/api/streamChat.ts`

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
): Promise<void>
```

Implementation:
- `fetch(`${import.meta.env.VITE_API_BASE_URL}/api/chat`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify(payload), signal })`
- Reads `response.body` with `getReader()` and `TextDecoder`
- Splits on newlines, strips `data: ` prefix
- Ignores `[DONE]` and `[ERROR]` sentinel values
- Calls `onChunk(text)` for every content chunk

The token is read from `import.meta.env.VITE_DEV_JWT_TOKEN` (same source as `apiClient`).

### `src/components/code-editor/CodeEditorPanel.tsx`

**State:**
```typescript
const sessionId = useRef<string>(crypto.randomUUID()); // stable per mount
const [filePath, setFilePath]     = useState<string>('');
const [code, setCode]             = useState<string>('');
const [suggestion, setSuggestion] = useState<string>('');
const [loading, setLoading]       = useState<boolean>(false);
const [error, setError]           = useState<string | null>(null);
```

**CopilotKit hooks:**
```typescript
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
  handler: async ({ suggestion }: { suggestion: string }): Promise<void> => {
    setSuggestion(suggestion);
  },
});
```

**"Get Suggestions" handler:**
```typescript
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
```

**Rendered JSX structure:**
```
<div className="flex flex-col h-full gap-4 p-4">
  <input placeholder="File path..." value={filePath} onChange={...} />
  <textarea value={code} onChange={...} placeholder="Paste code here..." />
  <button onClick={handleGetSuggestions} disabled={loading || !code.trim()}>
    {loading ? 'Loading…' : 'Get Suggestions'}
  </button>
  {error && <p className="text-red-600 text-sm">{error}</p>}
  {suggestion && (
    <div>
      <h3>Suggestion</h3>
      <div className="flex flex-wrap gap-1 mb-2">
        {extractAttributions(suggestion).map((src) => (
          <AttributionTag key={src} source={src} />
        ))}
      </div>
      <pre>{suggestion}</pre>
    </div>
  )}
</div>
```

### `src/components/code-editor/AttributionTag.tsx`

```typescript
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

### `frontend/src/App.tsx` changes

Add tab type and state, inline tab bar, and panel switching:

```typescript
type Tab = 'code' | 'docs' | 'query';

export default function App(): JSX.Element {
  const [activeTab, setActiveTab] = useState<Tab>('code');
  return (
    <div className="flex h-screen">
      <main className="flex flex-col flex-1 overflow-hidden">
        {/* Tab bar */}
        <nav className="flex border-b">
          {(['code', 'docs', 'query'] as Tab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 text-sm font-medium ${activeTab === tab ? 'border-b-2 border-blue-600 text-blue-600' : 'text-gray-500 hover:text-gray-700'}`}
            >
              {tab === 'code' ? 'Code Editor' : tab === 'docs' ? 'Doc Generator' : 'NL Query'}
            </button>
          ))}
        </nav>
        {/* Panels */}
        <div className="flex-1 overflow-auto">
          {activeTab === 'code' && <CodeEditorPanel />}
          {activeTab === 'docs' && (
            <div className="p-4 text-gray-400">Doc Generator coming soon (SPEC-24)</div>
          )}
          {activeTab === 'query' && (
            <div className="p-4 text-gray-400">NL Query coming soon (SPEC-25)</div>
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

---

## Tests

### `src/__tests__/CodeEditorPanel.test.tsx`

Mocks:
- `@copilotkit/react-core`: `useCopilotReadable` and `useCopilotAction` → no-ops
- `../lib/api/streamChat`: mock `streamChat` → resolves immediately with test chunk

Tests:
1. Renders file path input (`placeholder="File path..."`)
2. Renders code textarea (`placeholder="Paste code here..."`)
3. Typing in file path input updates value
4. Typing in textarea updates value
5. "Get Suggestions" button is disabled when code is empty
6. Clicking "Get Suggestions" calls `streamChat` with `mode: 'code'` and `current_file_path`
7. Suggestion panel hidden initially; visible after `streamChat` resolves with a chunk
8. Attribution tags rendered for `file:line` patterns in suggestion text

### `src/__tests__/streamChat.test.ts`

Tests:
1. Calls `onChunk` for each `data: <text>` line
2. Does not call `onChunk` for `data: [DONE]`
3. Does not call `onChunk` for `data: [ERROR] ...`
4. Handles empty `data: ` lines (no call)
5. Respects `AbortSignal` — throws `AbortError`

---

## Acceptance Criteria (from SPEC-23)

1. `CodeEditorPanel` renders with a file path input and code textarea
2. Typing in the textarea makes content available to the copilot via `useCopilotReadable`
3. Asking "what does this function do?" in the sidebar returns a response referencing the typed code
4. Clicking "Get Suggestions" sends code + file path with `mode: "code"` to `/api/chat`
5. Suggestions displayed with `file:line` attribution tags
6. `npm run typecheck` passes with no new errors
7. `npm run lint` passes with no new warnings
