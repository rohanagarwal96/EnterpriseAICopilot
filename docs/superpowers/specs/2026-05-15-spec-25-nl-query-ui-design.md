# SPEC-25: NL Query UI — Design

**Date:** 2026-05-15
**Status:** Approved

---

## Goal

Build the Natural Language Query UI panel — the final frontend spec before deployment. Developers type plain-English questions about the paperless-ngx database; the panel calls the already-implemented `POST /api/query` backend endpoint and renders the answer (prose or Markdown table) with an optional SQL explanation toggle and in-session query history.

---

## Dependencies

- SPEC-15 (NL Database Querying backend) — complete
- SPEC-22 (CopilotKit Integration / frontend scaffold) — complete
- SPEC-23 (Code Suggestion UI) — complete
- SPEC-24 (Documentation Generation UI) — complete

---

## Scope

- Single flat component `NLQueryPanel.tsx` following the same pattern as `CodeEditorPanel` and `DocGeneratorPanel`
- Left sidebar showing in-memory session query history
- Free-text input with Enter-to-submit; example chips visible only when input is empty
- Result display using `ReactMarkdown` with custom table components
- Copy-to-clipboard button on results (2s confirmation reset)
- SQL explanation toggle — shown only when the answer contains a `` ```sql ``` `` block
- Inline error display
- Vitest + React Testing Library test suite

## Out of Scope

- Persistent query history (localStorage or backend storage)
- CSV/export of results
- Streaming responses (backend returns a single JSON response)
- Pagination of results
- Authentication changes

---

## Architecture

### Component

**Option chosen:** Flat single-file panel (same as SPEC-23/24 pattern).

One file — `NLQueryPanel.tsx` — owns all state and renders all sections. No sub-component files. An `index.ts` re-exports the component.

### Layout

Two-column flex layout:

```
┌──────────────────────────────────────────────────────┐
│  History sidebar (~240px)  │  Main content area       │
│  ─────────────────────     │  ─────────────────────── │
│  [past question 1]         │  [textarea input]         │
│  [past question 2]         │  [example chips]          │
│  "No queries yet"          │  [result / error]         │
│                            │  [copy btn] [show SQL]    │
└──────────────────────────────────────────────────────┘
```

### State

```ts
question: string          // controlled textarea value
loading: boolean          // POST /api/query in-flight
error: string | null      // inline error message
answer: string | null     // Markdown string from API
showSql: boolean          // SQL toggle open/closed
copied: boolean           // copy confirmation (resets after 2s)
history: string[]         // past questions, newest first
```

`useSessionId()` generates the session ID passed to the API.

---

## Component Behaviour

### Left Sidebar

- Scrollable list of `history` entries rendered as buttons
- Clicking a history item populates `question` (does not auto-submit)
- Shows `"No queries yet"` in muted text when `history` is empty

### Input Area

- Full-width textarea, single-line feel; Enter submits, Shift+Enter inserts newline
- Submit button disabled when `loading === true` or `question.trim() === ''`
- When `question === ''`: renders a row of five example chips below the textarea
  - "How many documents are in the database?"
  - "What are the most common document types?"
  - "Which correspondents have the most documents?"
  - "Show me documents tagged as invoices"
  - "What documents were added in the last 30 days?"
- Clicking a chip sets `question` to the chip text (does not auto-submit)
- Chips disappear immediately once `question` is non-empty

### Result Area

Rendered only when `answer !== null`. Three stacked sections:

1. **Answer** — `ReactMarkdown` with custom `table`, `thead`, `tbody`, `tr`, `th`, `td` components applying Tailwind classes for readable table styling
2. **Copy button** — `navigator.clipboard.writeText(answer)`, shows "Copied!" for 2s then resets to "Copy"
3. **SQL toggle** — only rendered if `extractSql(answer)` returns non-null
   - Button text alternates: "Show SQL" / "Hide SQL"
   - SQL block rendered in `<pre>` with monospace styling when expanded

### SQL Extraction

Utility function inline in the component file:

```ts
function extractSql(answer: string): string | null {
  const match = answer.match(/```sql\n([\s\S]*?)```/);
  return match ? match[1].trim() : null;
}
```

### Error Display

Inline below the input area. Cleared on each new submission attempt.

---

## Data Flow

1. User submits question
2. Prepend `question` to `history`; set `loading: true`, clear `error` and `answer`
3. `apiClient.post('/api/query', { question, session_id })`
4. Success → set `answer: response.data.answer`, `showSql: false`, `loading: false`
5. Error → set `error: <message>`, `loading: false`

---

## API Contract

**Endpoint:** `POST /api/query`

**Request:**
```json
{ "question": "string", "session_id": "string" }
```

**Response:**
```json
{ "answer": "string" }
```

The `answer` string is Markdown. It may contain a `` ```sql ``` `` block at the end representing the executed query.

---

## Files Created / Modified

| File | Action |
|------|--------|
| `frontend/src/components/nl-query/NLQueryPanel.tsx` | Create |
| `frontend/src/components/nl-query/index.ts` | Create |
| `frontend/src/App.tsx` | Modify — replace "NL Query coming soon" placeholder with `<NLQueryPanel />` |
| `frontend/src/__tests__/NLQueryPanel.test.tsx` | Create |

---

## Test Plan

All tests use Vitest + React Testing Library, mirroring the patterns from `CodeEditorPanel.test.tsx` and `DocGeneratorPanel.test.tsx`.

Mocks required:
- `../lib/api/client` → `{ apiClient: { post: vi.fn() } }`
- `@copilotkit/react-core` → `{ useCopilotReadable: vi.fn(), useCopilotAction: vi.fn() }`
- `react-markdown` → passthrough `({ children }) => <div>{children}</div>`
- `navigator.clipboard` → `vi.stubGlobal`

Test cases:

| # | Scenario | Assertion |
|---|----------|-----------|
| 1 | Initial render | Submit button disabled; "No queries yet" in sidebar; chips visible |
| 2 | User types in textarea | Chips disappear; submit button enabled |
| 3 | Submit triggers API call | `apiClient.post` called with `{ question, session_id }` |
| 4 | Submit while loading | Submit button disabled; no duplicate API call |
| 5 | Successful response | Answer rendered; question added to history sidebar |
| 6 | History item clicked | Input populated with that question |
| 7 | API error | Error message displayed inline |
| 8 | Copy button | Clipboard written; "Copied!" shown; resets after 2s |
| 9 | SQL toggle hidden | When answer has no SQL block, toggle not rendered |
| 10 | SQL toggle shown | When answer has SQL block, toggle renders and shows/hides SQL |

---

## Acceptance Criteria

1. `npm run typecheck` passes with no errors on new files
2. `npm run lint` passes with no errors on new files
3. All 10 test cases above pass
4. Navigating to the "Query" tab in the app renders the panel (not the placeholder)
5. Submitting a question against the running backend returns and displays an answer
6. History sidebar updates after each submission
7. SQL toggle only appears when the answer contains a SQL block
8. Copy button resets to "Copy" after 2 seconds
