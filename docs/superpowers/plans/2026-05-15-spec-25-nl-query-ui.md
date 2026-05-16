# SPEC-25: NL Query UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Natural Language Query UI panel — a two-column layout with a query history sidebar, plain-English input with example chips, and a result area with ReactMarkdown rendering, a copy button, and an optional SQL toggle.

**Architecture:** Single flat component `NLQueryPanel.tsx` following the same pattern as `CodeEditorPanel` and `DocGeneratorPanel`. Tests are written in full before the component is implemented (TDD). The backend endpoint `POST /api/query` is already complete — this plan is 100% frontend.

**Tech Stack:** React 18, TypeScript (strict), Vitest, React Testing Library, ReactMarkdown, Tailwind CSS, Axios (`apiClient`), CopilotKit (`useCopilotReadable`)

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `frontend/src/components/nl-query/NLQueryPanel.tsx` | Create | All state, layout, and behaviour for the query panel |
| `frontend/src/components/nl-query/index.ts` | Create | Re-export `NLQueryPanel` |
| `frontend/src/__tests__/NLQueryPanel.test.tsx` | Create | 10 tests covering all acceptance criteria |
| `frontend/src/App.tsx` | Modify line 44-46 | Replace placeholder div with `<NLQueryPanel />` |

---

## Task 1: Create the spec branch and skeleton files

**Files:**
- Create: `frontend/src/components/nl-query/NLQueryPanel.tsx`
- Create: `frontend/src/components/nl-query/index.ts`

- [ ] **Step 1: Checkout main and create the spec branch**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
git checkout main
git pull origin main
git checkout -b spec/25-nl-query-ui
```

Expected: new branch `spec/25-nl-query-ui` checked out.

- [ ] **Step 2: Create the skeleton component**

Create `frontend/src/components/nl-query/NLQueryPanel.tsx`:

```tsx
import type { JSX } from 'react';

export function NLQueryPanel(): JSX.Element {
  return <div />;
}
```

- [ ] **Step 3: Create the index re-export**

Create `frontend/src/components/nl-query/index.ts`:

```ts
export { NLQueryPanel } from './NLQueryPanel';
```

- [ ] **Step 4: Commit the skeleton**

```bash
git add frontend/src/components/nl-query/NLQueryPanel.tsx frontend/src/components/nl-query/index.ts
git commit -m "[SPEC-25] add NLQueryPanel skeleton and index"
```

---

## Task 2: Write the complete test suite (all tests must fail)

**Files:**
- Create: `frontend/src/__tests__/NLQueryPanel.test.tsx`

- [ ] **Step 1: Create the test file with mocks and all 10 tests**

Create `frontend/src/__tests__/NLQueryPanel.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { JSX } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

vi.mock('@copilotkit/react-core', () => ({
  useCopilotReadable: vi.fn(),
}));

vi.mock('react-markdown', () => ({
  default: ({ children }: { children: string }): JSX.Element => (
    <div data-testid="markdown-output">{children}</div>
  ),
}));

vi.mock('../lib/api/client', () => ({
  apiClient: { post: vi.fn() },
}));

// Imported after mocks so they use the mock implementations
import { NLQueryPanel } from '../components/nl-query';
import { apiClient } from '../lib/api/client';

describe('NLQueryPanel', (): void => {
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

  // Test 1
  it('renders submit button disabled, history empty, and chips visible on initial render', (): void => {
    render(<NLQueryPanel />);
    expect(screen.getByRole('button', { name: /run query/i })).toBeDisabled();
    expect(screen.getByText('No queries yet')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'How many documents are in the database?' }),
    ).toBeInTheDocument();
  });

  // Test 2
  it('hides example chips when the question input is non-empty', async (): Promise<void> => {
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    expect(
      screen.queryByRole('button', { name: 'How many documents are in the database?' }),
    ).not.toBeInTheDocument();
  });

  // Test 3
  it('enables the submit button when the question is non-empty', async (): Promise<void> => {
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    expect(screen.getByRole('button', { name: /run query/i })).toBeEnabled();
  });

  // Test 4
  it('calls apiClient.post with the correct payload on submit', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'There are 5 documents.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'How many docs?');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/query',
      expect.objectContaining({
        question: 'How many docs?',
        session_id: expect.stringMatching(
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
        ),
      }),
    );
  });

  // Test 5
  it('disables the submit button and shows "Running…" while the request is in-flight', async (): Promise<void> => {
    (apiClient.post as Mock).mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    expect(screen.getByRole('button', { name: /running/i })).toBeDisabled();
  });

  // Test 6
  it('renders the answer and adds the question to history after a successful response', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'There are 5 documents.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'How many docs?');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: 'How many docs?' })).toBeInTheDocument();
  });

  // Test 7
  it('populates the input when a history item is clicked', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'Yes.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'First question');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'First question' })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'First question' }));
    expect(screen.getByPlaceholderText(/ask a question/i)).toHaveValue('First question');
  });

  // Test 8
  it('displays an error message when apiClient.post rejects', async (): Promise<void> => {
    (apiClient.post as Mock).mockRejectedValue(new Error('Server error'));
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Will fail');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByText('Server error')).toBeInTheDocument();
    });
  });

  // Test 9
  it('Copy button shows "Copied!" after click and reverts to "Copy" after 2 seconds', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'Result text.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Test');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
    vi.advanceTimersByTime(2001);
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
  });

  // Test 10
  it('does not render the SQL toggle when the answer contains no SQL block', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'No SQL here.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Test');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
    expect(screen.queryByRole('button', { name: /show sql/i })).not.toBeInTheDocument();
  });

  // Test 11
  it('SQL toggle shows and hides the SQL block', async (): Promise<void> => {
    const answerWithSql =
      'There are 5 docs.\n```sql\nSELECT COUNT(*) FROM documents_document;\n```';
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: answerWithSql } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Count docs');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: /show sql/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: /show sql/i }));
    expect(screen.getByText(/SELECT COUNT/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /hide sql/i }));
    expect(screen.queryByText(/SELECT COUNT/)).not.toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run the tests and confirm all fail**

```bash
cd "C:\Rohan\Enterprise AI Copilot\frontend"
npx vitest run src/__tests__/NLQueryPanel.test.tsx
```

Expected: **11 tests FAIL**. The component is a skeleton that returns `<div />`, so none of the queries will match.

- [ ] **Step 3: Commit the test file**

```bash
git add frontend/src/__tests__/NLQueryPanel.test.tsx
git commit -m "[SPEC-25] add failing test suite for NLQueryPanel (11 tests)"
```

---

## Task 3: Implement NLQueryPanel to make all tests pass

**Files:**
- Modify: `frontend/src/components/nl-query/NLQueryPanel.tsx`

- [ ] **Step 1: Replace the skeleton with the full implementation**

Overwrite `frontend/src/components/nl-query/NLQueryPanel.tsx` with:

```tsx
import { useState } from 'react';
import type { JSX } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Components } from 'react-markdown';
import { useCopilotReadable } from '@copilotkit/react-core';
import { apiClient } from '../../lib/api/client';
import { useSessionId } from '../../hooks/useSessionId';

const EXAMPLE_QUERIES = [
  'How many documents are in the database?',
  'What are the most common document types?',
  'Which correspondents have the most documents?',
  'Show me documents tagged as invoices',
  'What documents were added in the last 30 days?',
] as const;

function extractSql(answer: string): string | null {
  const match = answer.match(/```sql\n([\s\S]*?)```/);
  return match ? match[1].trim() : null;
}

const TABLE_COMPONENTS: Components = {
  table: ({ children }): JSX.Element => (
    <table className="w-full border-collapse border border-gray-300 text-xs">{children}</table>
  ),
  thead: ({ children }): JSX.Element => <thead className="bg-gray-50">{children}</thead>,
  tbody: ({ children }): JSX.Element => <tbody>{children}</tbody>,
  tr: ({ children }): JSX.Element => (
    <tr className="border-b border-gray-200">{children}</tr>
  ),
  th: ({ children }): JSX.Element => (
    <th className="border border-gray-300 px-2 py-1 text-left font-semibold">{children}</th>
  ),
  td: ({ children }): JSX.Element => (
    <td className="border border-gray-300 px-2 py-1">{children}</td>
  ),
};

export function NLQueryPanel(): JSX.Element {
  const sessionId = useSessionId();
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<string | null>(null);
  const [showSql, setShowSql] = useState(false);
  const [copied, setCopied] = useState(false);
  const [history, setHistory] = useState<string[]>([]);

  useCopilotReadable({ description: 'Current NL query input', value: question });

  async function handleSubmit(): Promise<void> {
    if (!question.trim() || loading) return;
    setHistory((prev) => [question, ...prev]);
    setLoading(true);
    setError(null);
    setAnswer(null);
    try {
      const response = await apiClient.post<{ answer: string }>('/api/query', {
        question,
        session_id: sessionId,
      });
      setAnswer(response.data.answer);
      setShowSql(false);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Query failed');
    } finally {
      setLoading(false);
    }
  }

  async function handleCopy(): Promise<void> {
    if (!answer) return;
    await navigator.clipboard.writeText(answer);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  const sql = answer !== null ? extractSql(answer) : null;
  const strippedAnswer =
    answer !== null ? answer.replace(/```sql[\s\S]*?```/g, '').trim() : '';

  return (
    <div className="flex h-full gap-4 p-4">
      {/* History sidebar */}
      <aside className="w-60 shrink-0 overflow-y-auto border-r border-gray-200 pr-3">
        <h2 className="mb-2 text-sm font-semibold text-gray-600">History</h2>
        {history.length === 0 ? (
          <p className="text-xs text-gray-400">No queries yet</p>
        ) : (
          <ul>
            {history.map((q, i) => (
              <li key={i}>
                <button
                  type="button"
                  className="w-full truncate py-1 text-left text-xs text-gray-700 hover:text-blue-600"
                  onClick={() => setQuestion(q)}
                >
                  {q}
                </button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      {/* Main content */}
      <div className="flex flex-1 flex-col gap-3">
        <textarea
          className="w-full resize-none rounded border border-gray-300 p-2 text-sm"
          rows={3}
          placeholder="Ask a question about the database..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              void handleSubmit();
            }
          }}
        />

        {question === '' && (
          <div className="flex flex-wrap gap-2">
            {EXAMPLE_QUERIES.map((q) => (
              <button
                key={q}
                type="button"
                className="rounded-full border border-gray-300 px-3 py-1 text-xs text-gray-600 hover:border-blue-400 hover:text-blue-600"
                onClick={() => setQuestion(q)}
              >
                {q}
              </button>
            ))}
          </div>
        )}

        <button
          type="button"
          className="self-start rounded bg-blue-600 px-4 py-2 text-sm text-white disabled:opacity-50"
          disabled={loading || !question.trim()}
          onClick={() => void handleSubmit()}
        >
          {loading ? 'Running…' : 'Run Query'}
        </button>

        {error !== null && <p className="text-sm text-red-600">{error}</p>}

        {answer !== null && (
          <div className="flex flex-col gap-2">
            <div className="prose prose-sm max-w-none">
              <ReactMarkdown components={TABLE_COMPONENTS}>{strippedAnswer}</ReactMarkdown>
            </div>

            <button
              type="button"
              className="self-start rounded border border-gray-300 px-3 py-1 text-xs text-gray-600 hover:border-blue-400"
              onClick={() => void handleCopy()}
            >
              {copied ? 'Copied!' : 'Copy'}
            </button>

            {sql !== null && (
              <div>
                <button
                  type="button"
                  className="text-xs text-blue-600 hover:underline"
                  onClick={() => setShowSql((prev) => !prev)}
                >
                  {showSql ? 'Hide SQL' : 'Show SQL'}
                </button>
                {showSql && (
                  <pre className="mt-1 overflow-x-auto rounded bg-gray-50 p-2 font-mono text-xs">
                    {sql}
                  </pre>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Run the tests and confirm all pass**

```bash
cd "C:\Rohan\Enterprise AI Copilot\frontend"
npx vitest run src/__tests__/NLQueryPanel.test.tsx
```

Expected: **11 tests PASS**, 0 fail.

If any tests fail, check:
- Mock hoisting: all `vi.mock(...)` calls must appear before their corresponding `import` statements
- The `'Running…'` button text uses an ellipsis character (`…`), not three dots (`...`) — match it in tests with `/running/i`
- Timer tests: `userEvent.setup` must include `advanceTimers: (ms) => vi.advanceTimersByTime(ms)`

- [ ] **Step 3: Commit the implementation**

```bash
git add frontend/src/components/nl-query/NLQueryPanel.tsx
git commit -m "$(cat <<'EOF'
[SPEC-25] implement NLQueryPanel - all 11 tests passing

- two-column layout: history sidebar + main content area
- example chips visible only when input is empty
- POST /api/query via apiClient with session_id
- ReactMarkdown renders prose and tables; SQL block stripped from main view
- copy button with 2s reset, SQL toggle gated on extractSql()
EOF
)"
```

---

## Task 4: Wire NLQueryPanel into App.tsx

**Files:**
- Modify: `frontend/src/App.tsx` (lines 1-6 for import, lines 44-46 for placeholder replacement)

- [ ] **Step 1: Add the import to App.tsx**

In `frontend/src/App.tsx`, add `NLQueryPanel` to the existing imports block (after line 5):

```tsx
import { NLQueryPanel } from './components/nl-query';
```

The imports section should now read:

```tsx
import { CopilotSidebar } from '@copilotkit/react-ui';
import { useState } from 'react';
import type { JSX } from 'react';
import { CodeEditorPanel } from './components/code-editor';
import { DocGeneratorPanel } from './components/doc-generator';
import { NLQueryPanel } from './components/nl-query';
```

- [ ] **Step 2: Replace the placeholder with the component**

In `frontend/src/App.tsx`, replace lines 44-46:

```tsx
          {activeTab === 'query' && (
            <div className="p-4 text-sm text-gray-400">NL Query coming soon (SPEC-25)</div>
          )}
```

with:

```tsx
          {activeTab === 'query' && <NLQueryPanel />}
```

- [ ] **Step 3: Run the full test suite**

```bash
cd "C:\Rohan\Enterprise AI Copilot\frontend"
npx vitest run
```

Expected: all tests pass (NLQueryPanel + existing suites). Zero failures.

- [ ] **Step 4: Run typecheck and lint**

```bash
cd "C:\Rohan\Enterprise AI Copilot\frontend"
npm run typecheck
npm run lint
```

Expected: no errors on either command.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/App.tsx
git commit -m "[SPEC-25] wire NLQueryPanel into App.tsx, replace placeholder"
```

---

## Task 5: Final verification and merge to main

- [ ] **Step 1: Run the pre-merge check script**

```bash
cd "C:\Rohan\Enterprise AI Copilot"
./scripts/pre-merge-check.sh
```

Expected: all checks pass (backend tests, frontend tests, lint, typecheck, docker-compose health).

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/25-nl-query-ui
```

- [ ] **Step 3: Update README.md — Specs Status table**

In `README.md`, find the SPEC-25 row and change status from `⏳ Not Started` to `✅ Complete`. Update the Branch column to `spec/25-nl-query-ui`.

- [ ] **Step 4: Update README.md — Changelog**

Append to the bottom of the Changelog section:

```
### SPEC-25 — NL Query UI (merged: 2026-05-15)
- Added NLQueryPanel with two-column layout (history sidebar + query area)
- Example chips visible when input is empty; hidden when user starts typing
- ReactMarkdown renders prose answers and Markdown tables with Tailwind styling
- Copy button with 2-second confirmation reset
- SQL toggle rendered only when backend answer includes a ```sql``` block
- In-memory session history; clicking a history item repopulates the input
- Tests: 11 passing, 0 failing
```

- [ ] **Step 5: Commit the README update and push**

```bash
git add README.md
git commit -m "[SPEC-25] update README: mark complete, add changelog entry"
git push origin main
```
