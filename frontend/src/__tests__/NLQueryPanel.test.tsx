import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { JSX } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

vi.mock('@copilotkit/react-core', () => ({
  useCopilotReadable: vi.fn(),
}));

vi.mock('react-markdown', () => ({
  default: ({ children }: { children: string }): JSX.Element => (
    <div data-testid="markdown-output">{children}</div>
  ),
}));

vi.mock('../lib/api/client', () => ({
  apiClient: { post: vi.fn() },
}));

// Imported after mocks so they use the mock implementations
import { NLQueryPanel } from '../components/nl-query';
import { apiClient } from '../lib/api/client';

describe('NLQueryPanel', (): void => {
  beforeEach((): void => {
    vi.stubGlobal('navigator', {
      clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    vi.useFakeTimers();
    vi.clearAllMocks();
  });

  afterEach((): void => {
    vi.useRealTimers();
  });

  // Test 1
  it('renders submit button disabled, history empty, and chips visible on initial render', (): void => {
    render(<NLQueryPanel />);
    expect(screen.getByRole('button', { name: /run query/i })).toBeDisabled();
    expect(screen.getByText('No queries yet')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'How many documents are in the database?' }),
    ).toBeInTheDocument();
  });

  // Test 2
  it('hides example chips when the question input is non-empty', async (): Promise<void> => {
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    expect(
      screen.queryByRole('button', { name: 'How many documents are in the database?' }),
    ).not.toBeInTheDocument();
  });

  // Test 3
  it('enables the submit button when the question is non-empty', async (): Promise<void> => {
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    expect(screen.getByRole('button', { name: /run query/i })).toBeEnabled();
  });

  // Test 4
  it('calls apiClient.post with the correct payload on submit', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'There are 5 documents.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'How many docs?');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/query',
      expect.objectContaining({
        question: 'How many docs?',
        session_id: expect.stringMatching(
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
        ),
      }),
    );
  });

  // Test 5
  it('disables the submit button and shows "Running…" while the request is in-flight', async (): Promise<void> => {
    (apiClient.post as Mock).mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'hello');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    expect(screen.getByRole('button', { name: /running/i })).toBeDisabled();
  });

  // Test 6
  it('renders the answer and adds the question to history after a successful response', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'There are 5 documents.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'How many docs?');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: 'How many docs?' })).toBeInTheDocument();
  });

  // Test 7
  it('populates the input when a history item is clicked', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'Yes.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'First question');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'First question' })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'First question' }));
    expect(screen.getByPlaceholderText(/ask a question/i)).toHaveValue('First question');
  });

  // Test 8
  it('displays an error message when apiClient.post rejects', async (): Promise<void> => {
    (apiClient.post as Mock).mockRejectedValue(new Error('Server error'));
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Will fail');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByText('Server error')).toBeInTheDocument();
    });
  });

  // Test 9
  it('Copy button shows "Copied!" after click and reverts to "Copy" after 2 seconds', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'Result text.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Test');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
    vi.advanceTimersByTime(2001);
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
  });

  // Test 10
  it('does not render the SQL toggle when the answer contains no SQL block', async (): Promise<void> => {
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: 'No SQL here.' } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Test');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
    expect(screen.queryByRole('button', { name: /show sql/i })).not.toBeInTheDocument();
  });

  // Test 11
  it('SQL toggle shows and hides the SQL block', async (): Promise<void> => {
    const answerWithSql =
      'There are 5 docs.\n```sql\nSELECT COUNT(*) FROM documents_document;\n```';
    (apiClient.post as Mock).mockResolvedValue({ data: { answer: answerWithSql } });
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
    render(<NLQueryPanel />);
    await user.type(screen.getByPlaceholderText(/ask a question/i), 'Count docs');
    await user.click(screen.getByRole('button', { name: /run query/i }));
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: /show sql/i })).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: /show sql/i }));
    expect(screen.getByText(/SELECT COUNT/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /hide sql/i }));
    expect(screen.queryByText(/SELECT COUNT/)).not.toBeInTheDocument();
  });
});
