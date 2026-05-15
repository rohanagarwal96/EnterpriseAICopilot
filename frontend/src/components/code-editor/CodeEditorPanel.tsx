import { useCopilotAction, useCopilotReadable } from '@copilotkit/react-core';
import type { JSX } from 'react';
import { useState } from 'react';
import { useSessionId } from '../../hooks/useSessionId';
import { streamChat } from '../../lib/api/streamChat';
import { AttributionTag, extractAttributions } from './AttributionTag';

export function CodeEditorPanel(): JSX.Element {
  const sessionId = useSessionId();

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
          session_id: sessionId,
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
