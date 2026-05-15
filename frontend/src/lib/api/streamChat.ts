export interface ChatPayload {
  message: string;
  session_id: string;
  mode: 'default' | 'code' | 'docs' | 'query';
  context?: {
    current_file_path?: string;
    current_file_content?: string;
    cursor_line?: number;
  };
}

export async function streamChat(
  payload: ChatPayload,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  const token = import.meta.env.VITE_DEV_JWT_TOKEN;
  const url = `${import.meta.env.VITE_API_BASE_URL}/api/chat`;

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw new Error(`HTTP error ${response.status}`);
  }

  if (!response.body) throw new Error('Response has no body');

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? '';

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const text = line.slice(6);
        if (!text || text === '[DONE]') continue;
        if (text.startsWith('[ERROR]')) {
          throw new Error(text.slice('[ERROR]'.length).trim() || 'Stream error from server');
        }
        onChunk(text);
      }
    }

    if (buffer.startsWith('data: ')) {
      const text = buffer.slice(6);
      if (!text || text === '[DONE]') {
        // nothing
      } else if (text.startsWith('[ERROR]')) {
        throw new Error(text.slice('[ERROR]'.length).trim() || 'Stream error from server');
      } else {
        onChunk(text);
      }
    }
  } finally {
    reader.releaseLock();
  }
}
