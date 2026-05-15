import axios, { type AxiosInstance } from 'axios';

function createApiClient(): AxiosInstance {
  const instance = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL,
  });
  instance.defaults.headers.common['Authorization'] =
    `Bearer ${import.meta.env.VITE_DEV_JWT_TOKEN}`;
  return instance;
}

export const apiClient: AxiosInstance = createApiClient();
