import { useState } from 'react';

export function useSessionId(): string {
  const [id] = useState<string>(() => crypto.randomUUID());
  return id;
}
