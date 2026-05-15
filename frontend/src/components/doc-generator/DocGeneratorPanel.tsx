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
          onChange={(e): void => setFilePath(e.target.value)}
        />
        <input
          type="text"
          className="w-48 border rounded px-3 py-2 text-sm font-mono"
          placeholder="Symbol (optional)"
          value={symbol}
          onChange={(e): void => setSymbol(e.target.value)}
        />
      </div>
      <div className="flex items-center gap-4">
        <select
          className="border rounded px-3 py-2 text-sm"
          value={format}
          onChange={(e): void => setFormat(e.target.value as Format)}
        >
          <option value="docstring">Python Docstring</option>
          <option value="markdown">Markdown Page</option>
          <option value="confluence">Confluence Format</option>
        </select>
        <button
          type="button"
          onClick={(): void => { void handleGenerate(); }}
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
