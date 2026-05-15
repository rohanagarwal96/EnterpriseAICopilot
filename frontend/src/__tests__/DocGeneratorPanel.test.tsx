import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { JSX } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

vi.mock('../lib/api/client', () => ({
  apiClient: { post: vi.fn() },
}));

vi.mock('react-markdown', () => ({
  default: ({ children }: { children: string }): JSX.Element => (
    <div data-testid="markdown-output">{children}</div>
  ),
}));

// Imported after mocks so they use the mock implementations
import { DocGeneratorPanel } from '../components/doc-generator/DocGeneratorPanel';
import { apiClient } from '../lib/api/client';

describe('DocGeneratorPanel', (): void => {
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

  it('renders file path input, symbol input, format select, and Generate button', (): void => {
    render(<DocGeneratorPanel />);
    expect(screen.getByPlaceholderText(/file path/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/symbol/i)).toBeInTheDocument();
    expect(screen.getByRole('combobox')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeInTheDocument();
  });

  it('Generate button is disabled when file path is empty', (): void => {
    render(<DocGeneratorPanel />);
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeDisabled();
  });

  it('Generate button enables after typing a file path', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    expect(screen.getByRole('button', { name: /generate docs/i })).toBeEnabled();
  });

  it('calls apiClient.post with correct payload on Generate click', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'result' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/docs/generate',
      expect.objectContaining({
        file_path: 'src/foo.py',
        format: 'docstring',
        session_id: expect.stringMatching(
          /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
        ),
      }),
    );
  });

  it('displays output in pre block after successful response (docstring format)', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({
      data: { documentation: '"""Consume a document."""' },
    });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('"""Consume a document."""')).toBeInTheDocument();
    });
  });

  it('renders markdown-output when format is markdown', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: '# Hello' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.selectOptions(screen.getByRole('combobox'), 'markdown');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByTestId('markdown-output')).toBeInTheDocument();
    });
  });

  it('shows error message when apiClient.post rejects', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockRejectedValue(new Error('Server error'));
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('Server error')).toBeInTheDocument();
    });
  });

  it('Copy button shows Copied! immediately after click', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'some doc' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('some doc')).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
  });

  it('Copy button reverts to Copy after 2 seconds', async (): Promise<void> => {
    const user = userEvent.setup({
      advanceTimers: (ms) => vi.advanceTimersByTime(ms),
    });
    (apiClient.post as Mock).mockResolvedValue({ data: { documentation: 'some doc' } });
    render(<DocGeneratorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.click(screen.getByRole('button', { name: /generate docs/i }));
    await waitFor((): void => {
      expect(screen.getByText('some doc')).toBeInTheDocument();
    });
    await user.click(screen.getByRole('button', { name: 'Copy' }));
    expect(screen.getByRole('button', { name: 'Copied!' })).toBeInTheDocument();
    vi.advanceTimersByTime(2001);
    await waitFor((): void => {
      expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument();
    });
  });
});
