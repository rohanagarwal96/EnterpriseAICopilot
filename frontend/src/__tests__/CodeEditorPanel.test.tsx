import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi, beforeEach, type Mock } from 'vitest';

// Capture useCopilotAction handler so tests can trigger it directly
let capturedActionHandler: ((args: { suggestion: string }) => Promise<void>) | undefined;

vi.mock('@copilotkit/react-core', () => ({
  useCopilotReadable: vi.fn(),
  useCopilotAction: vi.fn((config: {
    name: string;
    handler: (args: { suggestion: string }) => Promise<void>;
  }): void => {
    capturedActionHandler = config.handler;
  }),
}));

vi.mock('../lib/api/streamChat', () => ({
  streamChat: vi.fn(),
}));

import { CodeEditorPanel } from '../components/code-editor/CodeEditorPanel';
import { streamChat } from '../lib/api/streamChat';

describe('CodeEditorPanel', (): void => {
  beforeEach((): void => {
    capturedActionHandler = undefined;
    vi.clearAllMocks();
  });

  it('renders file path input', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByPlaceholderText(/file path/i)).toBeInTheDocument();
  });

  it('renders code textarea', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByPlaceholderText(/paste code here/i)).toBeInTheDocument();
  });

  it('Get Suggestions button is disabled when code textarea is empty', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.getByRole('button', { name: /get suggestions/i })).toBeDisabled();
  });

  it('Get Suggestions button enables after typing code', async (): Promise<void> => {
    const user = userEvent.setup();
    render(<CodeEditorPanel />);
    await user.type(screen.getByPlaceholderText(/paste code here/i), 'def foo(): pass');
    expect(screen.getByRole('button', { name: /get suggestions/i })).toBeEnabled();
  });

  it('calls streamChat with mode "code" and file context when clicked', async (): Promise<void> => {
    const user = userEvent.setup();
    (streamChat as Mock).mockResolvedValue(undefined);
    render(<CodeEditorPanel />);
    await user.type(screen.getByPlaceholderText(/file path/i), 'src/foo.py');
    await user.type(screen.getByPlaceholderText(/paste code here/i), 'def foo(): pass');
    await user.click(screen.getByRole('button', { name: /get suggestions/i }));
    expect(streamChat).toHaveBeenCalledWith(
      expect.objectContaining({
        mode: 'code',
        context: expect.objectContaining({ current_file_path: 'src/foo.py' }),
      }),
      expect.any(Function),
    );
  });

  it('suggestion panel is hidden initially', (): void => {
    render(<CodeEditorPanel />);
    expect(screen.queryByRole('heading', { name: /suggestion/i })).not.toBeInTheDocument();
  });

  it('suggestion panel appears when useCopilotAction handler is triggered', async (): Promise<void> => {
    render(<CodeEditorPanel />);
    await capturedActionHandler?.({ suggestion: 'Use a list comprehension' });
    await waitFor((): void => {
      expect(screen.getByText('Use a list comprehension')).toBeInTheDocument();
    });
  });

  it('renders AttributionTag for file:line patterns in suggestion', async (): Promise<void> => {
    render(<CodeEditorPanel />);
    await capturedActionHandler?.({ suggestion: 'See src/foo.py:10 for reference' });
    await waitFor((): void => {
      expect(screen.getByText('src/foo.py:10')).toBeInTheDocument();
    });
  });

  it('shows error message when streamChat rejects', async (): Promise<void> => {
    const user = userEvent.setup();
    (streamChat as Mock).mockRejectedValue(new Error('Network error'));
    render(<CodeEditorPanel />);
    await user.type(screen.getByPlaceholderText(/paste code here/i), 'def foo(): pass');
    await user.click(screen.getByRole('button', { name: /get suggestions/i }));
    await waitFor((): void => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });
});
