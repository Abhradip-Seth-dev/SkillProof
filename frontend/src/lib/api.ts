import axios from 'axios';
import { useAuth } from '@clerk/react';
import { useCallback } from 'react';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const publicApi = axios.create({
  baseURL: API_BASE_URL,
});

export function useApi() {
  const { getToken } = useAuth();

  const request = useCallback(
    async <T>(config: Parameters<typeof axios.request>[0]): Promise<T> => {
      const token = await getToken();
      const response = await axios.request<T>({
        baseURL: API_BASE_URL,
        ...config,
        headers: {
          ...config.headers,
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      });
      return response.data;
    },
    [getToken],
  );

  return { request };
}
