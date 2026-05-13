# SPEC-25: Natural Language Query UI

## Goal
Build the NL database query panel where developers ask plain-English questions
about the paperless-ngx database and see results formatted as tables or prose.
Includes a query history sidebar for the current session.

## Dependencies
- SPEC-22 (CopilotKit app shell)
- SPEC-15 (NL query backend feature)

## Scope
- `NLQueryPanel` component in `frontend/src/components/nl-query/`
- Free-text question input with submit on Enter
- Result display: Markdown table rendered as HTML table, or prose for non-tabular answers
- Query explanation section showing the SQL the agent ran
- Session query history list (in-memory, current session only)
- Example queries displayed as clickable chips when the input is empty
- `mode: "query"` passed in all requests

## Out of Scope
- Query persistence across sessions
- CSV export of results
- Code editor or doc generator panels (SPEC-23, 24)

## Acceptance Criteria
1. `NLQueryPanel` renders with a question input and example query chips
2. Submitting a question calls `POST /api/query`
3. Results are displayed — tabular data as an HTML table, prose as formatted text
4. SQL explanation is shown in a collapsible section below the result
5. Previous queries in the session are listed in a history sidebar
6. Clicking a history item re-populates the question input
7. `npm run typecheck` passes with no new errors

## Technical Design

### NLQueryPanel Component
```tsx
// src/components/nl-query/NLQueryPanel.tsx
import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { apiClient } from '../../lib/api/client';
import { useSessionId } from '../../hooks/useSessionId';
import { QueryHistory } from './QueryHistory';
import { ExampleChips } from './ExampleChips';

const EXAMPLES = [
  "How many documents are in the database?",
  "What are the most common document types?",
  "Which correspondents have the most documents?",
  "Show me documents tagged as invoices",
  "What documents were added in the last 30 days?",
];

interface QueryResult {
  question: string;
  answer: string;
  timestamp: string;
}

export function NLQueryPanel() {
  const sessionId = useSessionId();
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<QueryResult[]>([]);
  const [currentResult, setCurrentResult] = useState<QueryResult | null>(null);

  const handleSubmit = async (q: string = question) => {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const res = await apiClient.post('/api/query', {
        question: q,
        session_id: sessionId,
      });
      const result: QueryResult = {
        question: q,
        answer: res.data.answer,
        timestamp: new Date().toISOString(),
      };
      setCurrentResult(result);
      setHistory(h => [result, ...h]);
      setQuestion('');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full gap-4 p-4">
      {/* History sidebar */}
      <QueryHistory
        history={history}
        onSelect={item => { setQuestion(item.question); setCurrentResult(item); }}
      />

      {/* Main panel */}
      <div className="flex-1 flex flex-col gap-4">
        <div className="flex gap-2">
          <input
            className="flex-1 border rounded px-3 py-2"
            placeholder="Ask a question about the database..."
            value={question}
            onChange={e => setQuestion(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSubmit()}
          />
          <button
            onClick={() => handleSubmit()}
            disabled={!question.trim() || loading}
            className="bg-blue-600 text-white px-4 py-2 rounded disabled:opacity-50"
          >
            {loading ? '...' : 'Ask'}
          </button>
        </div>

        {!question && history.length === 0 && (
          <ExampleChips examples={EXAMPLES} onSelect={handleSubmit} />
        )}

        {currentResult && (
          <ResultDisplay result={currentResult} />
        )}
      </div>
    </div>
  );
}
```

### ResultDisplay Component
Parses the agent response to separate the SQL explanation from the result:
```tsx
function ResultDisplay({ result }: { result: QueryResult }) {
  const [showSQL, setShowSQL] = useState(false);

  // Agent response format: SQL block followed by result
  const sqlMatch = result.answer.match(/```sql\n([\s\S]*?)```/);
  const sql = sqlMatch ? sqlMatch[1] : null;
  const displayAnswer = result.answer.replace(/```sql[\s\S]*?```/, '').trim();

  return (
    <div className="flex flex-col gap-3">
      <div className="border rounded p-4">
        <ReactMarkdown
          components={{
            table: ({node, ...props}) => (
              <table className="w-full border-collapse text-sm" {...props} />
            ),
            th: ({node, ...props}) => (
              <th className="border px-2 py-1 bg-gray-100 text-left" {...props} />
            ),
            td: ({node, ...props}) => (
              <td className="border px-2 py-1" {...props} />
            ),
          }}
        >
          {displayAnswer}
        </ReactMarkdown>
      </div>

      {sql && (
        <div>
          <button
            onClick={() => setShowSQL(s => !s)}
            className="text-sm text-gray-500 underline"
          >
            {showSQL ? 'Hide' : 'Show'} SQL
          </button>
          {showSQL && (
            <pre className="mt-2 bg-gray-900 text-green-400 p-3 rounded text-sm overflow-auto">
              {sql}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
```

## Test Plan

`src/__tests__/NLQueryPanel.test.tsx`:
- Assert panel renders with input and example chips
- Assert submitting a question calls the API (mocked)
- Assert result is added to history after successful response
- Assert clicking a history item repopulates the input

`src/__tests__/ResultDisplay.test.tsx`:
- Assert SQL block is extracted and shown behind toggle
- Assert Markdown table is rendered with correct HTML elements

## Files Created / Modified
```
frontend/
└── src/
    ├── components/
    │   └── nl-query/
    │       ├── NLQueryPanel.tsx        (new)
    │       ├── QueryHistory.tsx        (new)
    │       ├── ExampleChips.tsx        (new)
    │       ├── ResultDisplay.tsx       (new)
    │       └── index.ts                (new)
    ├── App.tsx                         (updated — NLQueryPanel added as tab)
    └── __tests__/
        ├── NLQueryPanel.test.tsx       (new)
        └── ResultDisplay.test.tsx      (new)
```
