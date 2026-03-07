import { apiClient } from "@/services/api/client";
import type {
  AuthSession,
  AuthSessionApiResponse,
  LoginPayload,
  RegisterPayload,
} from "@/types/auth";

export function normalizeAuthSession(payload: AuthSessionApiResponse): AuthSession {
  return {
    accessToken: payload.access_token,
    tokenType: payload.token_type,
    expiresAt: payload.expires_at,
    refreshExpiresAt: payload.refresh_expires_at,
    user: payload.user,
  };
}

export async function login(payload: LoginPayload): Promise<AuthSession> {
  const response = await apiClient.post<AuthSessionApiResponse>("/v1/auth/login", payload);
  return normalizeAuthSession(response.data);
}

export async function register(payload: RegisterPayload): Promise<AuthSession> {
  const response = await apiClient.post<AuthSessionApiResponse>("/v1/auth/register", payload);
  return normalizeAuthSession(response.data);
}

export async function logout(): Promise<void> {
  await apiClient.post("/v1/auth/logout");
}

export async function getMe(): Promise<{ email: string }> {
  const response = await apiClient.get<{ email: string }>("/v1/auth/me");
  return response.data;
}

export async function refreshSession(): Promise<AuthSession> {
  const response = await apiClient.post<AuthSessionApiResponse>("/v1/auth/refresh");
  return normalizeAuthSession(response.data);
}
