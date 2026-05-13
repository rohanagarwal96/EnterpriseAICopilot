# SPEC-23: Inline Code Suggestion UI

## Goal
Build the code editor panel where developers can paste or type code, ask the
copilot for suggestions, and see context-aware completions grounded in the
paperless-ngx codebase. Uses CopilotKit's textarea integration for inline
suggestions.

## Dependencies
- SPEC-22 (CopilotKit app shell)
- SPEC-13 (code suggestion backend feature)

## Scope
- `CodeEditorPanel` component in `frontend/src/components/code-editor/`
- CopilotKit `useCopilotReadable` to expose current file content to the copilot
- CopilotKit `useCopilotAction` to trigger suggestion requests
- File path input field
- Code textarea with syntax highlighting (using `react-syntax-highlighter`)
- Suggestion display panel showing the agent's response with source attributions
- `mode: "code"` passed in all requests from this panel

## Out of Scope
- A full Monaco editor (textarea is sufficient for testing purposes)
- File system browsing
- Documentation generation (SPEC-24)

## Acceptance Criteria
1. `CodeEditorPanel` renders with a file path input and code textarea
2. Typing in the textarea makes the content available to the copilot via `useCopilotReadable`
3. Asking "what does this function do?" in the chat sidebar returns a response that references the typed code
4. Clicking "Get Suggestions" sends the current code + file path with `mode: "code"` to the backend
5. Suggestions are displayed with file path attributions formatted as `file:line`
6. `npm run typecheck` passes with no new errors

## Technical Design

### CodeEditorPanel Component
```tsx
// src/components/code-editor/CodeEditorPanel.tsx
import { useCopilotReadable, useCopilotAction } from '@copilotkit/react-core';
import { useState } from 'react';

export function CodeEditorPanel() {
  const [filePath, setFilePath] = useState('');
  const [code, setCode] = useState('');
  const [suggestion, setSuggestion] = useState('');

  // Expose current editor content to the copilot
  useCopilotReadable({
    description: "The code currently open in the editor",
    value: { filePath, code, cursorLine: 0 },
  });

  // Register an action the copilot can trigger
  useCopilotAction({
    name: "suggestCodeImprovement",
    description: "Get code suggestions based on the current file",
    parameters: [
      { name: "suggestion", type: "string", description: "The code suggestion" }
    ],
    handler: async ({ suggestion }) => {
      setSuggestion(suggestion);
    },
  });

  return (
    <div className="flex flex-col h-full gap-4 p-4">
      <input
        type="text"
        placeholder="File path (e.g. src/paperless/consumer.py)"
        value={filePath}
        onChange={e => setFilePath(e.target.value)}
        className="border rounded px-3 py-2 text-sm font-mono"
      />
      <textarea
        value={code}
        onChange={e => setCode(e.target.value)}
        className="flex-1 border rounded p-3 font-mono text-sm resize-none"
        placeholder="Paste code here..."
      />
      {suggestion && (
        <div className="border-t pt-4">
          <h3 className="font-semibold mb-2">Suggestion</h3>
          <pre className="bg-gray-50 p-3 rounded text-sm overflow-auto">
            {suggestion}
          </pre>
        </div>
      )}
    </div>
  );
}
```

### API Integration
Direct "Get Suggestions" button triggers a POST to `/api/chat` with:
```typescript
{
  message: `Review this code and suggest improvements:\n\n${code}`,
  session_id: sessionId,
  mode: "code",
  context: {
    current_file_path: filePath,
    current_file_content: code.slice(0, 2000),
    cursor_line: 0,
  }
}
```

### Source Attribution Display
Parse the agent response for patterns like `src/paperless/consumer.py:42-89`
and render them as highlighted attribution tags:
```tsx
function AttributionTag({ source }: { source: string }) {
  return (
    <span className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded font-mono">
      {source}
    </span>
  );
}
```

### Layout Integration
Add `CodeEditorPanel` as a tab in the main app layout alongside the NL Query
and Doc Generator panels (added in SPEC-24 and SPEC-25).

## Test Plan

`src/__tests__/CodeEditorPanel.test.tsx`:
- Assert panel renders file path input and textarea
- Assert typing in textarea updates state
- Assert `useCopilotReadable` is called with correct value structure (mocked)
- Assert suggestion panel appears when suggestion state is set

## Files Created / Modified
```
frontend/
└── src/
    ├── components/
    │   └── code-editor/
    │       ├── CodeEditorPanel.tsx     (new)
    │       ├── AttributionTag.tsx      (new)
    │       └── index.ts                (new)
    ├── App.tsx                         (updated — CodeEditorPanel added to layout)
    └── __tests__/
        └── CodeEditorPanel.test.tsx    (new)
```
