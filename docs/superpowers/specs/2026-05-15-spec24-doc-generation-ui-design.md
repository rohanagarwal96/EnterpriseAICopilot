# SPEC-24 Design: Documentation Generation UI

**Date:** 2026-05-15
**Spec:** SPEC-24 — Documentation Generation UI
**Status:** Approved, ready for implementation

---

## Goal

Build `DocGeneratorPanel`: a form where developers provide a file path, optional symbol name, and output format, then receive AI-generated documentation via `POST /api/docs/generate`. The panel is wired into the "Doc Generator" tab that SPEC-23 created as a placeholder in `App.tsx`.

---

## Architecture

```
New files:
  frontend/src/hooks/useSessionId.ts
  frontend/src/components/doc-generator/DocGeneratorPanel.tsx
  frontend/src/components/doc-generator/index.ts
  frontend/src/__tests__/DocGeneratorPanel.test.tsx

Modified files:
  frontend/src/components/code-editor/CodeEditorPanel.tsx  ← swap inline useState → useSessionId()
  frontend/src/App.tsx                                     ← replace placeholder with DocGeneratorPanel
  frontend/src/__tests__/App.test.tsx                      ← add DocGeneratorPanel mock, update tab test
  frontend/package.json                                    ← add react-markdown
```

`useSessionId` is extracted now (not in SPEC-23) because SPEC-24 creates the first second consumer — the extraction is motivated by actual reuse, not speculation.

---

## `useSessionId` Hook

**`frontend/src/hooks/useSessionId.ts`**

```typescript
import { useState } from 'react';

export function useSessionId(): string {
  const [id] = useState<string>(() => crypto.randomUUID());
  return id;
}
```

- Uses `crypto.randomUUID()` (no external dependency — same as SPEC-23's inline pattern)
- `useState` lazy initialiser ensures exactly one UUID per component mount
- `CodeEditorPanel` is updated to import and call this hook, replacing its inline `useState(() => crypto.randomUUID())`

---

## `DocGeneratorPanel` Component

**State:**
```typescript
type Format = 'docstring' | 'markdown' | 'confluence';

const sessionId                   = useSessionId();
const [filePath, setFilePath]     = useState<string>('');
const [symbol, setSymbol]         = useState<string>('');
const [format, setFormat]         = useState<Format>('docstring');
const [output, setOutput]         = useState<string>('');
const [loading, setLoading]       = useState<boolean>(false);
const [copied, setCopied]         = useState<boolean>(false);
const [error, setError]           = useState<string | null>(null);
```

**`handleGenerate(): Promise<void>`** — full error handling:
```typescript
async function handleGenerate(): Promise<void> {
  if (!filePath.trim()) return;
  setLoading(true);
  setOutput('');
  setError(null);
  try {
    const res = await apiClient.post<{ documentation: string }>('/api/docs/generate', {
      file_path: filePath,
      symbol: symbol.trim() || undefined,
      format,
      session_id: sessionId,
    });
    setOutput(res.data.documentation);
  } catch (err: unknown) {
    setError(err instanceof Error ? err.message : 'Generation failed');
  } finally {
    setLoading(false);
  }
}
```

**`handleCopy(): void`** — non-async clipboard call:
```typescript
function handleCopy(): void {
  void navigator.clipboard.writeText(output);
  setCopied(true);
  setTimeout(() => setCopied(false), 2000);
}
```

`void` on the clipboard Promise is intentional — clipboard errors are not surfaced to the user in this context.

**Output display logic:**
- `format === 'markdown'` → `<div className="p-4 prose max-w-none"><ReactMarkdown>{output}</ReactMarkdown></div>`
- all other formats → `<pre className="p-4 text-sm font-mono whitespace-pre-wrap">{output}</pre>`

**JSX structure:**
```
<div className="flex flex-col gap-4 p-4 h-full">
  <div className="flex gap-2">
    <input placeholder="File path..." />           ← file path (flex-1)
    <input placeholder="Symbol (optional)" />      ← symbol (w-48)
  </div>
  <div className="flex items-center gap-4">
    <select>                                       ← format selector
      <option value="docstring">Python Docstring</option>
      <option value="markdown">Markdown Page</option>
      <option value="confluence">Confluence Format</option>
    </select>
    <button disabled={!filePath.trim() || loading}> ← Generate Docs
      {loading ? 'Generating…' : 'Generate Docs'}
    </button>
  </div>
  {error && <p className="text-red-600 text-sm">{error}</p>}
  {output && (
    <div className="flex-1 relative border rounded overflow-auto">
      <button className="absolute top-2 right-2 ...">  ← Copy button
        {copied ? 'Copied!' : 'Copy'}
      </button>
      {/* markdown or pre output */}
    </div>
  )}
</div>
```

---

## Backend Contract

`POST /api/docs/generate` (SPEC-14, already implemented)

Request body:
```json
{ "file_path": "src/paperless/consumer.py", "symbol": "consume", "format": "docstring", "session_id": "uuid" }
```
- `symbol` is optional; omit when empty (send `undefined`, not `""`)
- `format` is `"docstring" | "markdown" | "confluence"`

Response:
```json
{ "documentation": "\"\"\"Consume a document...\"\"\"\n" }
```

---

## App.tsx Changes

Replace the placeholder:
```tsx
// Before (SPEC-23 placeholder):
{activeTab === 'docs' && (
  <div className="p-4 text-sm text-gray-400">Doc Generator coming soon (SPEC-24)</div>
)}

// After:
{activeTab === 'docs' && <DocGeneratorPanel />}
```

Add import at top of `App.tsx`:
```typescript
import { DocGeneratorPanel } from './components/doc-generator';
```

---

## Tests

**`frontend/src/__tests__/DocGeneratorPanel.test.tsx`**

Mocks needed:
```typescript
vi.mock('../lib/api/client', () => ({ apiClient: { post: vi.fn() } }));
vi.mock('react-markdown', () => ({
  default: ({ children }: { children: string }): JSX.Element =>
    <div data-testid="markdown-output">{children}</div>,
}));
beforeEach(() => {
  vi.stubGlobal('navigator', {
    clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
  });
  vi.useFakeTimers();
});
afterEach(() => { vi.useRealTimers(); });
```

8 tests:
1. Renders file path input, symbol input, format select, and Generate button
2. Generate button disabled when file path is empty
3. Generate button enabled after typing a file path
4. Calls `apiClient.post('/api/docs/generate', ...)` with `format`, `file_path`, `session_id`
5. Displays output in `<pre>` after successful response (docstring format)
6. Renders `data-testid="markdown-output"` when format is markdown and output present
7. Shows error paragraph when `apiClient.post` rejects
8. Copy button shows "Copied!" immediately; reverts after `vi.advanceTimersByTime(2000)`

**`App.test.tsx` changes:**
- Add `vi.mock('../components/doc-generator', () => ({ DocGeneratorPanel: (): JSX.Element => <div data-testid="doc-generator-panel" /> }))`
- Update "switches to Doc Generator placeholder on tab click" test: expect `getByTestId('doc-generator-panel')` instead of `getByText(/Doc Generator coming soon/)`

---

## Acceptance Criteria (from SPEC-24)

1. `DocGeneratorPanel` renders with file path input, symbol input, format selector, and Generate button
2. Clicking Generate with a valid file path calls `POST /api/docs/generate`
3. Generated docstring output displayed in a code block
4. Generated markdown output rendered as formatted HTML
5. Copy button copies output to clipboard and shows "Copied!" confirmation
6. Loading spinner/text shown while generation in progress
7. `npm run typecheck` passes with no new errors
8. `npm run lint` passes with no new warnings

---

## Files Created / Modified

**New:**
- `frontend/src/hooks/useSessionId.ts`
- `frontend/src/components/doc-generator/DocGeneratorPanel.tsx`
- `frontend/src/components/doc-generator/index.ts`
- `frontend/src/__tests__/DocGeneratorPanel.test.tsx`

**Modified:**
- `frontend/src/components/code-editor/CodeEditorPanel.tsx` — use `useSessionId()` hook
- `frontend/src/App.tsx` — import DocGeneratorPanel, replace placeholder
- `frontend/src/__tests__/App.test.tsx` — add mock, update tab test
- `frontend/package.json` — add `react-markdown`
