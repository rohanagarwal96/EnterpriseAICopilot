# SPEC-24: Documentation Generation UI

## Goal
Build the documentation generation panel where developers provide a file path
and optional symbol name, choose an output format, and receive AI-generated
documentation grounded in the actual source code.

## Dependencies
- SPEC-22 (CopilotKit app shell)
- SPEC-14 (doc generation backend feature)

## Scope
- `DocGeneratorPanel` component in `frontend/src/components/doc-generator/`
- Inputs: file path, symbol name (optional), format selector (docstring / markdown / confluence)
- Loading state with streaming output
- Output display: syntax-highlighted for docstring, rendered Markdown for markdown format
- Copy-to-clipboard button for the generated output
- `mode: "docs"` passed in all requests from this panel

## Out of Scope
- Pushing generated docs to Confluence (future feature)
- Batch documentation generation
- Code editor panel (SPEC-23)

## Acceptance Criteria
1. `DocGeneratorPanel` renders with file path input, symbol input, format selector, and Generate button
2. Clicking Generate with a valid file path calls `POST /api/docs/generate`
3. Generated docstring output is displayed in a code block
4. Generated markdown output is rendered as formatted HTML
5. Copy button copies output to clipboard and shows a "Copied!" confirmation
6. A loading spinner is shown while generation is in progress
7. `npm run typecheck` passes with no new errors

## Technical Design

### DocGeneratorPanel Component
```tsx
// src/components/doc-generator/DocGeneratorPanel.tsx
import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { apiClient } from '../../lib/api/client';
import { useSessionId } from '../../hooks/useSessionId';

type Format = 'docstring' | 'markdown' | 'confluence';

export function DocGeneratorPanel() {
  const sessionId = useSessionId();
  const [filePath, setFilePath] = useState('');
  const [symbol, setSymbol] = useState('');
  const [format, setFormat] = useState<Format>('docstring');
  const [output, setOutput] = useState('');
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  const handleGenerate = async () => {
    setLoading(true);
    setOutput('');
    try {
      const res = await apiClient.post('/api/docs/generate', {
        file_path: filePath,
        symbol: symbol || undefined,
        format,
        session_id: sessionId,
      });
      setOutput(res.data.documentation);
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => {
    navigator.clipboard.writeText(output);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="flex flex-col gap-4 p-4 h-full">
      <div className="flex gap-2">
        <input
          className="flex-1 border rounded px-3 py-2 text-sm font-mono"
          placeholder="File path (e.g. src/paperless/consumer.py)"
          value={filePath}
          onChange={e => setFilePath(e.target.value)}
        />
        <input
          className="w-48 border rounded px-3 py-2 text-sm font-mono"
          placeholder="Symbol (optional)"
          value={symbol}
          onChange={e => setSymbol(e.target.value)}
        />
      </div>

      <div className="flex items-center gap-4">
        <select
          className="border rounded px-3 py-2 text-sm"
          value={format}
          onChange={e => setFormat(e.target.value as Format)}
        >
          <option value="docstring">Python Docstring</option>
          <option value="markdown">Markdown Page</option>
          <option value="confluence">Confluence Format</option>
        </select>
        <button
          onClick={handleGenerate}
          disabled={!filePath || loading}
          className="bg-blue-600 text-white px-4 py-2 rounded disabled:opacity-50"
        >
          {loading ? 'Generating...' : 'Generate Docs'}
        </button>
      </div>

      {output && (
        <div className="flex-1 relative border rounded overflow-auto">
          <button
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
            <pre className="p-4 text-sm font-mono">{output}</pre>
          )}
        </div>
      )}
    </div>
  );
}
```

### useSessionId Hook
```typescript
// src/hooks/useSessionId.ts
import { useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';

export function useSessionId(): string {
  const id = useRef(uuidv4());
  return id.current;
}
```

## Test Plan

`src/__tests__/DocGeneratorPanel.test.tsx`:
- Assert panel renders with all inputs and Generate button
- Assert Generate button is disabled when file path is empty
- Assert API is called with correct payload on Generate click (mocked axios)
- Assert output is displayed after successful API response
- Assert Copy button shows "Copied!" after click

## Files Created / Modified
```
frontend/
└── src/
    ├── components/
    │   └── doc-generator/
    │       ├── DocGeneratorPanel.tsx   (new)
    │       └── index.ts                (new)
    ├── hooks/
    │   └── useSessionId.ts             (new)
    ├── App.tsx                         (updated — DocGeneratorPanel added as tab)
    └── __tests__/
        └── DocGeneratorPanel.test.tsx  (new)
package.json                            (updated — react-markdown, uuid)
```
