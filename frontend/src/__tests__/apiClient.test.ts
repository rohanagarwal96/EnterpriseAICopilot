import { describe, expect, it } from 'vitest';

// import.meta.env.VITE_* is set to test values by vite.config.ts test.env
import { apiClient } from '../lib/api/client';

describe('apiClient', (): void => {
  it('sets Authorization header from VITE_DEV_JWT_TOKEN', (): void => {
    const authHeader = apiClient.defaults.headers.common['Authorization'];
    expect(authHeader).toBe('Bearer test-token');
  });

  it('sets baseURL from VITE_API_BASE_URL', (): void => {
    expect(apiClient.defaults.baseURL).toBe('http://test-backend');
  });
});
