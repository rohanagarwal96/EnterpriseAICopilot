import { beforeEach, describe, expect, it, vi } from 'vitest';
import { streamChat, type ChatPayload } from '../lib/api/streamChat';

function makeStream(lines: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller): void {
      for (const line of lines) {
        controller.enqueue(encoder.encode(line + '\n'));
      }
      controller.close();
    },
  });
}

const payload: ChatPayload = {
  message: 'review this',
  session_id: 'sess-1',
  mode: 'code',
};

describe('streamChat', (): void => {
  beforeEach((): void => {
    vi.restoreAllMocks();
  });

  it('calls onChunk for each data line', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: hello', 'data: world', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['hello', 'world']);
  });

  it('ignores [DONE] sentinel', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: text', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['text']);
  });

  it('throws on [ERROR] lines from server', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: [ERROR] something went wrong', 'data: [DONE]']),
    }));
    await expect(streamChat(payload, vi.fn())).rejects.toThrow('something went wrong');
  });

  it('ignores empty data lines', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: makeStream(['data: ', 'data: real', 'data: [DONE]']),
    }));
    const chunks: string[] = [];
    await streamChat(payload, (c) => chunks.push(c));
    expect(chunks).toEqual(['real']);
  });

  it('throws when fetch rejects (e.g. abort)', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('Aborted', 'AbortError')));
    await expect(streamChat(payload, vi.fn())).rejects.toThrow('Aborted');
  });

  it('sends Authorization header', async (): Promise<void> => {
    const mockFetch = vi.fn().mockResolvedValue({ ok: true, body: makeStream(['data: [DONE]']) });
    vi.stubGlobal('fetch', mockFetch);
    await streamChat(payload, vi.fn());
    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect((init.headers as Record<string, string>)['Authorization']).toBe('Bearer test-token');
  });

  it('throws on HTTP error status', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      body: null,
    }));
    await expect(streamChat(payload, vi.fn())).rejects.toThrow('HTTP error 401');
  });

  it('throws when response body is null', async (): Promise<void> => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      body: null,
    }));
    await expect(streamChat(payload, vi.fn())).rejects.toThrow('Response has no body');
  });
});
