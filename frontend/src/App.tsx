import { CopilotSidebar } from '@copilotkit/react-ui';
import type { JSX } from 'react';

export default function App(): JSX.Element {
  return (
    <div className="flex h-screen">
      <main className="flex-1 overflow-auto p-4">
        <h1 className="text-2xl font-bold">Enterprise AI Copilot</h1>
        {/* Feature panels added in SPEC-23, 24, 25 */}
      </main>
      <CopilotSidebar
        defaultOpen={true}
        instructions="You are an AI copilot for developers working on paperless-ngx."
        labels={{ title: 'Dev Copilot', placeholder: 'Ask about the codebase...' }}
      />
    </div>
  );
}
