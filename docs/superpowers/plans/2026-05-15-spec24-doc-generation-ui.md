# SPEC-24: Documentation Generation UI — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `DocGeneratorPanel` — a form that calls `POST /api/docs/generate` and displays AI-generated docstrings, markdown, or Confluence-format documentation with a copy-to-clipboard button.

**Architecture:** Extract a shared `useSessionId` hook (used by this panel and `CodeEditorPanel`), then build `DocGeneratorPanel` as a self-contained component that uses `apiClient.post` (not SSE) since the docs endpoint returns JSON. `react-markdown` renders markdown-format output; `<pre>` handles all other formats. The "Doc Generator" tab placeholder in `App.tsx` is replaced with the live panel.

**Tech Stack:** React 18, TypeScript 5 strict, Vite, Tailwind CSS, Axios (`apiClient`), `react-markdown`, Vitest + jsdom + `@testing-library/react`, `vi.useFakeTimers` for clipboard revert test.

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `frontend/src/hooks/useSessionId.ts` | **Create** | Shared hook returning stable UUID per mount |
| `frontend/src/components/doc-generator/DocGeneratorPanel.tsx` | **Create** | Self-contained doc generation panel |
| `frontend/src/components/doc-generator/index.ts` | **Create** | Re-export |
| `frontend/src/__tests__/useSessionId.test.ts` | **Create** | Hook unit tests |
| `frontend/src/__tests__/DocGeneratorPanel.test.tsx` | **Create** | Component tests |
| `frontend/src/components/code-editor/CodeEditorPanel.tsx` | **Modify** | Import and use `useSessionId()` hook |
| `frontend/src/App.tsx` | **Modify** | Import DocGeneratorPanel, replace placeholder |
| `frontend/src/__tests__/App.test.tsx` | **Modify** | Add DocGeneratorPanel mock, update tab test |
| `frontend/package.json` | **Modify** | Add `react-markdown` dependency |

---

### Task 1: Create spec branch

**Files:** (git only)

- [ ] **Step 1: Checkout main and create branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main && git pull origin main
git checkout -b spec/24-doc-generation-ui
```

Expected: `Switched to a new branch 'spec/24-doc-generation-ui'`

---

### Task 2: Install `react-markdown` and TDD `useSessionId` hook

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/src/hooks/useSessionId.ts`
- Create: `frontend/src/__tests__/useSessionId.test.ts`

- [ ] **Step 1: Add `react-markdown` to `package.json`**

In `frontend/package.json`, add to the `"dependencies"` section:

```json
"react-markdown": "^9.0.0"
```

Then install:

```bash
cd frontend
npm install
```

Expected: `react-markdown` added to `node_modules/` without errors.

- [ ] **Step 2: Write the failing hook test**

Create `frontend/src/__tests__/useSessionId.test.ts`:

```typescript
import { renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { useSessionId } from '../hooks/useSessionId';

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

describe('useSessionId', (): void => {
  it('returns a valid UUID v4 string', (): void => {
    const { result } = renderHook((): string => useSessionId());
    expect(result.current).toMatch(UUID_RE);
  });

  it('returns the same ID across re-renders', (): void => {
    const { result, rerender } = renderHook((): string => useSessionId());
    const first = result.current;
    rerender();
    expect(result.current).toBe(first);
  });
});
```

- [ ] **Step 3: Run and confirm FAIL**

```bash
npm test -- --run src/__tests__/useSessionId.test.ts
```

Expected: `Error: Failed to resolve import "../hooks/useSessionId"`

- [ ] **Step 4: Create `frontend/src/hooks/useSessionId.ts`**

```typescript
import { useState } from 'react';

export function useSessionId(): string {
  const [id] = useState<string>(() => crypto.randomUUID());
  return id;
}
```

- [ ] **Step 5: Run and confirm PASS**

```bash
npm test -- --run src/__tests__/useSessionId.test.ts
```

Expected:
```
✓ src/__tests__/useSessionId.test.ts (2)
  ✓ useSessionId > returns a valid UUID v4 string
  ✓ useSessionId > returns the same ID across re-renders
```

---

### Task 3: Update `CodeEditorPanel` to use `useSessionId`

**Files:**
- Modify: `frontend/src/components/code-editor/CodeEditorPanel.tsx`

- [ ] **Step 1: Read current CodeEditorPanel.tsx top section**

Current lines 1-9 (for reference — do not modify anything except what is specified):
```tsx
import { useCopilotAction, useCopilotReadable } from '@copilotkit/react-core';
import type { JSX } from 'react';
import { useState } from 'react';
import { streamChat } from '../../lib/api/streamChat';
import { AttributionTag, extractAttributions } from './AttributionTag';

export function CodeEditorPanel(): JSX.Element {
  const [sessionId] = useState<string>(() => crypto.randomUUID());
  ...
```

- [ ] **Step 2: Add `useSessionId` import and replace the inline session ID**

Make exactly two edits:

1. After `import { useState } from 'react';` (line 3), add a new import line:
```typescript
import { useSessionId } from '../../hooks/useSessionId';
```

2. Replace line 8:
```typescript
// Before:
  const [sessionId] = useState<string>(() => crypto.randomUUID());
// After:
  const sessionId = useSessionId();
```

The `useState` import on line 3 stays — it is still used for `filePath`, `code`, `suggestion`, `loading`, `error`.

- [ ] **Step 3: Run all tests to confirm no regressions**

```bash
cd frontend
npm test -- --run
```

Expected: all existing tests still pass (33 tests: 32 previous + 2 new useSessionId tests). Zero failures.

---

### Task 4: TDD — `DocGeneratorPanel`

**Files:**
- Create: `frontend/src/__tests__/DocGeneratorPanel.test.tsx`
- Create: `frontend/src/components/doc-generator/DocGeneratorPanel.tsx`
- Create: `frontend/src/components/doc-generator/index.ts`

- [ ] **Step 1: Write the failing test**

Create `frontend/src/__tests__/DocGeneratorPanel.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { JSX } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

vi.mock('../lib/api/client', () => ({
  apiClient: { post: vi.fn() },
}));

vi.mock('react-markdown', () => ({
  default: ({ children }: { children: string }): JSX.Element => (
    <div data-testid="markdown-output">{children}</div>
  ),
}));

// Imported after mocks so they use the mock implementations
import { DocGeneratorPanel } from '../components/doc-generator/DocGeneratorPanel';
import { apiClient } from '../lib/api/client';

describe('DocGeneratorPanel', (): void => {
  beforeEach((): void => {
    vi.stubGlobal('navigator', {
      clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    vi.useFakeTimers();
    vi.clearAllMocks();
  });

  afterEach((): void => {
    vi.useRealTimers();
  });

  it('renders file path input, symbol input, format select, and Generate button', (): void => {
    render(<DocGeneratorPanel />);
    expect(screen.getByPlaceholderText(/file path/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/symbol/i)).toBeInTheDocument();
    expect(screen.getByRole('combobox')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeInTheDocument();
  });

  it('Generate button is disabled when file path is empty', (): void => {
    render(<DocGeneratorPanel />);
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeDisabled();
  });

  it('Generate button enables after typing a file path', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeEnabled();
  });

  it('calls apiClient.post with correct payload on Generate click', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'result' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/docs/generate',
      expect.objectContaining({
        file_path: 'src/foo.py',
        format: 'docstring',
        session_id: expect.stringMatching(
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
        ),
      }),
    );
  });

  it('displays output in pre block after successful response (docstring format)', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({
      data: { documentation: '"""Consume a document."""' },
    });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('"""Consume a document."""')).toBeInTheDocument();
    });
  });

  it('renders markdown-output when format is markdown', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: '# Hello' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.selectOptions(screen.getByRole('combobox'), 'markdown');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
  });

  it('shows error message when apiClient.post rejects', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockRejectedValue(new Error('Server error'));
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('Server error')).toBeInTheDocument();
    });
  });

  it('Copy button shows Copied! immediately after click', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'some doc' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('some doc')).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
  });

  it('Copy button reverts to Copy after 2 seconds', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'some doc' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('some doc')).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
    vi.advanceTimersByTime(2001);
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
  });
});
```

- [ ] **Step 2: Run and confirm FAIL**

```bash
cd frontend
npm test -- --run src/__tests__/DocGeneratorPanel.test.tsx
```

Expected: `Error: Failed to resolve import "../components/doc-generator/DocGeneratorPanel"`

- [ ] **Step 3: Create `frontend/src/components/doc-generator/DocGeneratorPanel.tsx`**

```tsx
import ReactMarkdown from 'react-markdown';
import type { JSX } from 'react';
import { useState } from 'react';
import { apiClient } from '../../lib/api/client';
import { useSessionId } from '../../hooks/useSessionId';

type Format = 'docstring' | 'markdown' | 'confluence';

export function DocGeneratorPanel(): JSX.Element {
  const sessionId = useSessionId();
  const [filePath, setFilePath] = useState<string>('');
  const [symbol, setSymbol]     = useState<string>('');
  const [format, setFormat]     = useState<Format>('docstring');
  const [output, setOutput]     = useState<string>('');
  const [loading, setLoading]   = useState<boolean>(false);
  const [copied, setCopied]     = useState<boolean>(false);
  const [error, setError]       = useState<string | null>(null);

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

  function handleCopy(): void {
    void navigator.clipboard.writeText(output);
    setCopied(true);
    setTimeout((): void => setCopied(false), 2000);
  }

  return (
    <div className="flex flex-col gap-4 p-4 h-full">
      <div className="flex gap-2">
        <input
          type="text"
          className="flex-1 border rounded px-3 py-2 text-sm font-mono"
          placeholder="File path (e.g. src/paperless/consumer.py)"
          value={filePath}
          onChange={(e) => setFilePath(e.target.value)}
        />
        <input
          type="text"
          className="w-48 border rounded px-3 py-2 text-sm font-mono"
          placeholder="Symbol (optional)"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
        />
      </div>
      <div className="flex items-center gap-4">
        <select
          className="border rounded px-3 py-2 text-sm"
          value={format}
          onChange={(e) => setFormat(e.target.value as Format)}
        >
          <option value="docstring">Python Docstring</option>
          <option value="markdown">Markdown Page</option>
          <option value="confluence">Confluence Format</option>
        </select>
        <button
          type="button"
          onClick={handleGenerate}
          disabled={!filePath.trim() || loading}
          className="bg-blue-600 text-white px-4 py-2 rounded text-sm disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {loading ? 'Generating…' : 'Generate Docs'}
        </button>
      </div>
      {error && <p className="text-red-600 text-sm">{error}</p>}
      {output && (
        <div className="flex-1 relative border rounded overflow-auto">
          <button
            type="button"
            onClick={handleCopy}
            className="absolute top-2 right-2 text-xs bg-white border rounded px-2 py-1"
          >
            {copied ? 'Copied!' : 'Copy'}
          </button>
          {format === 'markdown' ? (
            <div className="p-4 prose max-w-none">
              <ReactMarkdown>{output}</ReactMarkdown>
            </div>
          ) : (
            <pre className="p-4 text-sm font-mono whitespace-pre-wrap">{output}</pre>
          )}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Create `frontend/src/components/doc-generator/index.ts`**

```typescript
export { DocGeneratorPanel } from './DocGeneratorPanel';
```

- [ ] **Step 5: Run and confirm PASS**

```bash
cd frontend
npm test -- --run src/__tests__/DocGeneratorPanel.test.tsx
```

Expected:
```
✓ src/__tests__/DocGeneratorPanel.test.tsx (8)
  ✓ DocGeneratorPanel > renders file path input, symbol input, format select, and Generate button
  ✓ DocGeneratorPanel > Generate button is disabled when file path is empty
  ✓ DocGeneratorPanel > Generate button enables after typing a file path
  ✓ DocGeneratorPanel > calls apiClient.post with correct payload on Generate click
  ✓ DocGeneratorPanel > displays output in pre block after successful response (docstring format)
  ✓ DocGeneratorPanel > renders markdown-output when format is markdown
  ✓ DocGeneratorPanel > shows error message when apiClient.post rejects
  ✓ DocGeneratorPanel > Copy button shows Copied! immediately after click
  ✓ DocGeneratorPanel > Copy button reverts to Copy after 2 seconds
```

Wait — that is 9 test descriptions above but the "Step 5" says 8. The plan has 8 tests listed in the design doc. Let me recount: render, disabled, enabled, payload, pre output, markdown output, error, copy immediately, copy reverts = 9 tests. Update expected count to **9 tests passing**.

---

### Task 5: Update `App.tsx` and `App.test.tsx`

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/__tests__/App.test.tsx`

- [ ] **Step 1: Update `frontend/src/App.tsx`**

Two changes:

1. Add this import after the existing `import { CodeEditorPanel } from './components/code-editor';` line:
```typescript
import { DocGeneratorPanel } from './components/doc-generator';
```

2. Replace the placeholder (lines ~42-44):
```tsx
// Before:
          {activeTab === 'docs' && (
            <div className="p-4 text-sm text-gray-400">Doc Generator coming soon (SPEC-24)</div>
          )}
// After:
          {activeTab === 'docs' && <DocGeneratorPanel />}
```

- [ ] **Step 2: Update `frontend/src/__tests__/App.test.tsx`**

Two changes:

1. Add a new `vi.mock` block after the existing `vi.mock('../components/code-editor', ...)`:
```typescript
vi.mock('../components/doc-generator', () => ({
  DocGeneratorPanel: (): JSX.Element => <div data-testid="doc-generator-panel" />,
}));
```

2. Update the "switches to Doc Generator placeholder on tab click" test (lines 46-52).

Replace:
```typescript
  it('switches to Doc Generator placeholder on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Doc Generator' }));
    expect(screen.getByText(/Doc Generator coming soon/)).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });
```

With:
```typescript
  it('switches to Doc Generator panel on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Doc Generator' }));
    expect(screen.getByTestId('doc-generator-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });
```

- [ ] **Step 3: Run all frontend tests**

```bash
cd frontend
npm test -- --run
```

Expected: **43 tests passing** (34 previous + 9 DocGeneratorPanel) across 7 test files. Zero failures.

Breakdown:
- `useSessionId.test.ts`: 2
- `apiClient.test.ts`: 2
- `streamChat.test.ts`: 8
- `AttributionTag.test.tsx`: 6
- `CodeEditorPanel.test.tsx`: 8
- `DocGeneratorPanel.test.tsx`: 9
- `App.test.tsx`: 7 (one test name updated, behavior unchanged)

Wait — 2+2+8+6+8+9+7 = 42. Let me recount: useSessionId(2) + apiClient(2) + streamChat(8) + Attribution(6) + CodeEditor(8) + DocGenerator(9) + App(7) = 42 tests.

---

### Task 6: Typecheck, lint, and commit

**Files:** (fixes may touch any frontend file)

- [ ] **Step 1: Run typecheck**

```bash
cd frontend
npm run typecheck
```

Expected: no output (zero errors).

Common issues:
- `ReactMarkdown` import — if TypeScript complains, add `@types/react-markdown` or check if `react-markdown` v9 ships its own types (it does — no separate `@types` package needed)
- `e.target.value as Format` cast in the `onChange` handler for `<select>` — this is safe since the `value` attribute only allows our three option values

- [ ] **Step 2: Run lint**

```bash
npm run lint
```

Expected: no output (zero warnings — `--max-warnings 0`).

Common issues:
- `handleGenerate` and `handleCopy` are named functions inside the component — must have explicit return types (`: Promise<void>` and `: void` respectively — already present in the implementation above)
- `setTimeout((): void => setCopied(false), 2000)` — the callback arrow function needs `: void` — already present

- [ ] **Step 3: Commit**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git add frontend/src/ frontend/package.json
git commit -m "[SPEC-24] add documentation generation UI panel

- useSessionId hook: shared crypto.randomUUID() hook for all panels
- CodeEditorPanel: replaced inline useState with useSessionId()
- DocGeneratorPanel: file path + symbol + format selector + Generate button
- POST /api/docs/generate via apiClient, catch block for error display
- react-markdown renders markdown format; pre block for docstring/confluence
- Copy button with 2s Copied! state using navigator.clipboard
- App.tsx: Doc Generator tab now shows DocGeneratorPanel
- Tests: 42 frontend unit tests passing

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

### Task 7: Merge to main and update README

**Files:** `README.md`

- [ ] **Step 1: Checkout main and merge**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git merge spec/24-doc-generation-ui
```

- [ ] **Step 2: Update Specs Status table in README.md**

Find the SPEC-24 row and change status to `✅ Complete`:
```markdown
| SPEC-24 | Documentation Generation UI | spec/24-doc-generation-ui | ✅ Complete |
```

- [ ] **Step 3: Append to Changelog section**

```markdown
### SPEC-24 — Documentation Generation UI (merged: 2026-05-15)
- useSessionId hook extracted (shared by CodeEditorPanel and DocGeneratorPanel)
- DocGeneratorPanel: file path, optional symbol, format selector (docstring/markdown/confluence)
- POST /api/docs/generate via Axios apiClient (JSON response, not SSE)
- react-markdown renders markdown output; pre block for docstring and confluence
- Copy-to-clipboard with 2-second "Copied!" confirmation
- Doc Generator tab now live in 3-tab layout (was placeholder)
- Tests: 42 frontend unit tests passing
```

- [ ] **Step 4: Commit README**

```bash
git add README.md
git commit -m "[SPEC-24] update README: mark complete, add changelog entry

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Self-Review

| Spec requirement | Covered by |
|---|---|
| DocGeneratorPanel with file path, symbol, format selector, Generate button | Task 4 (tests + impl) |
| Clicking Generate calls POST /api/docs/generate | Task 4 (test: "calls apiClient.post with correct payload") |
| Docstring output in code block | Task 4 (test: "displays output in pre block") |
| Markdown output rendered as HTML | Task 4 (test: "renders markdown-output") + react-markdown |
| Copy button → Copied! + clipboard | Task 4 (tests 8 + 9) |
| Loading spinner/text during generation | Task 4 impl (button shows "Generating…") |
| typecheck + lint pass | Task 6 |
| useSessionId hook shared by CodeEditorPanel | Tasks 2 + 3 |
| App.tsx placeholder replaced | Task 5 |
| App.test.tsx mock updated | Task 5 |
| react-markdown installed | Task 2 |
| Merge + README | Task 7 |
