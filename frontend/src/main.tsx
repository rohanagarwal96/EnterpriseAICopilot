import { CopilotKit } from '@copilotkit/react-core';
import '@copilotkit/react-ui/styles.css';
import type { JSX } from 'react';
import { Component, StrictMode } from 'react';
import type { ErrorInfo, ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error: Error): { error: Error } {
    return { error };
  }
  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('React crash:', error, info);
  }
  render(): ReactNode {
    if (this.state.error) {
      return (
        <div style={{ padding: 32, fontFamily: 'monospace', color: '#c00' }}>
          <h2>App crashed</h2>
          <pre style={{ whiteSpace: 'pre-wrap', fontSize: 13 }}>
            {this.state.error.message}
            {'\n\n'}
            {this.state.error.stack}
          </pre>
        </div>
      );
    }
    return this.props.children;
  }
}

const runtimeUrl = `${import.meta.env.VITE_API_BASE_URL}/api/copilotkit`;
const token = import.meta.env.VITE_DEV_JWT_TOKEN;

function Root(): JSX.Element {
  return (
    <StrictMode>
      <ErrorBoundary>
        <CopilotKit runtimeUrl={runtimeUrl} headers={{ Authorization: `Bearer ${token}` }} useSingleEndpoint={false}>
          <App />
        </CopilotKit>
      </ErrorBoundary>
    </StrictMode>
  );
}

const rootEl = document.getElementById('root');
if (!rootEl) {
  throw new Error('Root element #root not found');
}
createRoot(rootEl).render(<Root />);
