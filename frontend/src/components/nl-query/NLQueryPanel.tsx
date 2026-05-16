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
  const match = answer.match(/```sql\n?([\s\S]*?)```/);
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
    answer !== null ? answer.replace(/```sql\n?[\s\S]*?```/g, '').trim() : '';

  return (
    <div className="flex h-full gap-4 p-4">
      <aside className="w-60 shrink-0 overflow-y-auto border-r border-gray-200 pr-3">
        <h2 className="mb-2 text-sm font-semibold text-gray-600">History</h2>
        {history.length === 0 ? (
          <p className="text-xs text-gray-400">No queries yet</p>
        ) : (
          <ul>
            {history.map((q, i) => (
              <li key={`${i}-${q}`}>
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
