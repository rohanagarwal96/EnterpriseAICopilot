import { CopilotSidebar } from '@copilotkit/react-ui';
import { useState } from 'react';
import type { JSX } from 'react';
import { CodeEditorPanel } from './components/code-editor';
import { DocGeneratorPanel } from './components/doc-generator';

type Tab = 'code' | 'docs' | 'query';

const TAB_LABELS: Record<Tab, string> = {
  code: 'Code Editor',
  docs: 'Doc Generator',
  query: 'NL Query',
};

export default function App(): JSX.Element {
  const [activeTab, setActiveTab] = useState<Tab>('code');

  return (
    <div className="flex h-screen">
      <main className="flex flex-col flex-1 overflow-hidden">
        <div className="px-4 py-3 border-b">
          <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
        </div>
        <nav className="flex border-b" aria-label="Feature tabs">
          {(['code', 'docs', 'query'] as Tab[]).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setActiveTab(tab)}
              aria-selected={activeTab === tab}
              className={`px-4 py-2 text-sm font-medium ${
                activeTab === tab
                  ? 'border-b-2 border-blue-600 text-blue-600'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {TAB_LABELS[tab]}
            </button>
          ))}
        </nav>
        <div className="flex-1 overflow-auto">
          {activeTab === 'code' && <CodeEditorPanel />}
          {activeTab === 'docs' && <DocGeneratorPanel />}
          {activeTab === 'query' && (
            <div className="p-4 text-sm text-gray-400">NL Query coming soon (SPEC-25)</div>
          )}
        </div>
      </main>
      <CopilotSidebar
        defaultOpen={true}
        instructions="You are an AI copilot for developers working on paperless-ngx. You have access to the current code open in the editor."
        labels={{ title: 'Dev Copilot', placeholder: 'Ask about the codebase...' }}
        useSingleEndpoint={false}
      />
    </div>
  );
}
