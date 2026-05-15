import { renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { useSessionId } from '../hooks/useSessionId';

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

describe('useSessionId', (): void => {
  it('returns a valid UUID v4 string', (): void => {
    const { result } = renderHook((): string => useSessionId());
    expect(result.current).toMatch(UUID_RE);
  });

  it('returns the same ID across re-renders', (): void => {
    const { result, rerender } = renderHook((): string => useSessionId());
    const first = result.current;
    rerender();
    expect(result.current).toBe(first);
  });
});
