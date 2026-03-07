import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/services/api/client";
import {
  getMe,
  login,
  logout,
  normalizeAuthSession,
  refreshSession,
  register,
} from "@/services/api/auth";

vi.mock("@/services/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

const authPayload = {
  access_token: "token-123",
  token_type: "Bearer",
  expires_at: "2026-03-01T00:00:00Z",
  refresh_expires_at: "2026-03-02T00:00:00Z",
  user: { email: "user@voiceforge.ai" },
};

describe("auth api unit helpers", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("normalizes auth payload to frontend session shape", () => {
    const session = normalizeAuthSession(authPayload);

    expect(session).toEqual({
      accessToken: "token-123",
      tokenType: "Bearer",
      expiresAt: "2026-03-01T00:00:00Z",
      refreshExpiresAt: "2026-03-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    });
  });

  it("authenticates with login endpoint", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: authPayload });

    const session = await login({ email: "user@voiceforge.ai", password: "password123" });

    expect(apiClient.post).toHaveBeenCalledWith("/v1/auth/login", {
      email: "user@voiceforge.ai",
      password: "password123",
    });
    expect(session.accessToken).toBe("token-123");
  });

  it("registers with register endpoint", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: authPayload });

    const session = await register({ email: "new@voiceforge.ai", password: "password123" });

    expect(apiClient.post).toHaveBeenCalledWith("/v1/auth/register", {
      email: "new@voiceforge.ai",
      password: "password123",
    });
    expect(session.user.email).toBe("user@voiceforge.ai");
  });

  it("logs out through logout endpoint", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} });

    await expect(logout()).resolves.toBeUndefined();

    expect(apiClient.post).toHaveBeenCalledWith("/v1/auth/logout");
  });

  it("loads current user profile from me endpoint", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { email: "me@voiceforge.ai" } });

    const me = await getMe();

    expect(apiClient.get).toHaveBeenCalledWith("/v1/auth/me");
    expect(me).toEqual({ email: "me@voiceforge.ai" });
  });

  it("refreshes auth session", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: authPayload });

    const session = await refreshSession();

    expect(apiClient.post).toHaveBeenCalledWith("/v1/auth/refresh");
    expect(session.refreshExpiresAt).toBe("2026-03-02T00:00:00Z");
  });
});
