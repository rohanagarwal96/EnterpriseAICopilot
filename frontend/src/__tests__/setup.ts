import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Expose `jest` as a global alias for `vi` so that @testing-library/dom's
// jestFakeTimersAreEnabled() detection works when vi.useFakeTimers() is active.
// Without this, waitFor() falls back to real setInterval which gets faked out
// and causes test timeouts.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
(globalThis as any).jest = vi;
