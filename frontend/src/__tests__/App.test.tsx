import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { type ReactNode, type JSX } from 'react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';

vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({ children }: { children: ReactNode }): JSX.Element => <>{children}</>,
}));

vi.mock('@copilotkit/react-ui', () => ({
  CopilotSidebar: (): JSX.Element => <div data-testid="copilot-sidebar" />,
}));

vi.mock('../components/code-editor', () => ({
  CodeEditorPanel: (): JSX.Element => <div data-testid="code-editor-panel" />,
}));

vi.mock('../components/doc-generator', () => ({
  DocGeneratorPanel: (): JSX.Element => <div data-testid="doc-generator-panel" />,
}));

vi.mock('../components/nl-query', () => ({
  NLQueryPanel: (): JSX.Element => <div data-testid="nl-query-panel" />,
}));

describe('App', (): void => {
  it('renders without crashing', (): void => {
    render(<App />);
  });

  it('shows the CopilotKit sidebar', (): void => {
    render(<App />);
    expect(screen.getByTestId('copilot-sidebar')).toBeInTheDocument();
  });

  it('shows the Enterprise AI Copilot heading', (): void => {
    render(<App />);
    expect(screen.getByRole('heading', { name: 'Enterprise AI Copilot' })).toBeInTheDocument();
  });

  it('shows Code Editor panel by default', (): void => {
    render(<App />);
    expect(screen.getByTestId('code-editor-panel')).toBeInTheDocument();
  });

  it('shows all three tab buttons', (): void => {
    render(<App />);
    expect(screen.getByRole('button', { name: 'Code Editor' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Doc Generator' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'NL Query' })).toBeInTheDocument();
  });

  it('switches to Doc Generator panel on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'Doc Generator' }));
    expect(screen.getByTestId('doc-generator-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });

  it('switches to NL Query panel on tab click', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(screen.getByRole('button', { name: 'NL Query' }));
    expect(screen.getByTestId('nl-query-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('code-editor-panel')).not.toBeInTheDocument();
  });
});
