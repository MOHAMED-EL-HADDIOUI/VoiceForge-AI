import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";

import { dispatchAuthExpiredEvent } from "@/lib/auth-events";
import { env } from "@/lib/env";
import { useAuthStore } from "@/store/auth-store";
import { usePreferencesStore } from "@/store/preferences-store";
import type { AuthSession, AuthSessionApiResponse } from "@/types/auth";

interface RetriableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

function getCsrfTokenFromCookie(): string | null {
  const match = document.cookie.match(/(?:^|; )csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

function normalizeAuthSession(payload: AuthSessionApiResponse): AuthSession {
  return {
    accessToken: payload.access_token,
    tokenType: payload.token_type,
    expiresAt: payload.expires_at,
    refreshExpiresAt: payload.refresh_expires_at,
    user: payload.user,
  };
}

export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 20_000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

const refreshClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 20_000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

let refreshPromise: Promise<AuthSession> | null = null;

async function refreshAccessToken(): Promise<AuthSession> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = refreshClient
    .post<AuthSessionApiResponse>("/v1/auth/refresh")
    .then((response) => {
      const session = normalizeAuthSession(response.data);
      useAuthStore.getState().setSession(session);
      return session;
    })
    .finally(() => {
      refreshPromise = null;
    });

  return refreshPromise;
}

apiClient.interceptors.request.use((config) => {
  const nextConfig = { ...config };
  const session = useAuthStore.getState().session;
  const apiKeyOverride = usePreferencesStore.getState().apiKeyOverride.trim();
  const csrfToken = getCsrfTokenFromCookie();

  const headers = { ...((nextConfig.headers as Record<string, string>) ?? {}) };

  if (csrfToken) headers["x-csrf-token"] = csrfToken;
  if (session?.accessToken) headers.Authorization = `Bearer ${session.accessToken}`;
  if (env.apiKey) headers["x-api-key"] = env.apiKey;
  if (apiKeyOverride) headers["x-api-key"] = apiKeyOverride;
  if (env.apiKeyId) headers["x-api-key-id"] = env.apiKeyId;

  nextConfig.headers = headers as unknown as InternalAxiosRequestConfig["headers"];
  return nextConfig;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const request = error.config as RetriableRequestConfig | undefined;
    const status = error.response?.status;
    const isRefreshRequest = request?.url?.includes("/v1/auth/refresh");
    const isLoginRequest = request?.url?.includes("/v1/auth/login");
    const isRegisterRequest = request?.url?.includes("/v1/auth/register");

    if (
      !request ||
      request._retry ||
      status !== 401 ||
      !env.requireAuth ||
      isRefreshRequest ||
      isLoginRequest ||
      isRegisterRequest
    ) {
      throw error;
    }

    request._retry = true;

    try {
      const session = await refreshAccessToken();
      request.headers = {
        ...((request.headers as Record<string, string>) ?? {}),
        Authorization: `Bearer ${session.accessToken}`,
      } as unknown as InternalAxiosRequestConfig["headers"];
      return await apiClient.request(request);
    } catch {
      useAuthStore.getState().clearSession();
      dispatchAuthExpiredEvent();
      throw error;
    }
  },
);

export function toWebSocketBaseUrl(httpBaseUrl: string): string {
  const base = httpBaseUrl.replace(/\/+$/, "");
  if (base.startsWith("https://")) return base.replace("https://", "wss://");
  if (base.startsWith("http://")) return base.replace("http://", "ws://");
  return base;
}
