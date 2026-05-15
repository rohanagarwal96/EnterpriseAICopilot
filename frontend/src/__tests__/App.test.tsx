import { render, screen } from '@testing-library/react';
import { type ReactNode, type JSX } from 'react';
import { describe, expect, it, vi } from 'vitest';
import App from '../App';

vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({ children }: { children: ReactNode }): JSX.Element => <>{children}</>,
}));

vi.mock('@copilotkit/react-ui', () => ({
  CopilotSidebar: (): JSX.Element => <div data-testid="copilot-sidebar" />,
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
    expect(
      screen.getByRole('heading', { name: 'Enterprise AI Copilot' })
    ).toBeInTheDocument();
  });
});
