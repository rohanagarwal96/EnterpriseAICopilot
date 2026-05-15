import { CopilotKit } from '@copilotkit/react-core';
import '@copilotkit/react-ui/styles.css';
import type { JSX } from 'react';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

const runtimeUrl = `${import.meta.env.VITE_API_BASE_URL}/api/copilotkit`;
const token = import.meta.env.VITE_DEV_JWT_TOKEN;

function Root(): JSX.Element {
  return (
    <StrictMode>
      <CopilotKit runtimeUrl={runtimeUrl} agent="copilot" headers={{ Authorization: `Bearer ${token}` }}>
        <App />
      </CopilotKit>
    </StrictMode>
  );
}

const rootEl = document.getElementById('root');
if (!rootEl) {
  throw new Error('Root element #root not found');
}
createRoot(rootEl).render(<Root />);
