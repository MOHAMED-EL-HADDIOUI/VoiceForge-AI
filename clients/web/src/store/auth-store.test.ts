import { beforeEach, describe, expect, it } from "vitest";

import { getAccessToken, isAuthenticated, useAuthStore } from "@/store/auth-store";

describe("auth store", () => {
  beforeEach(() => {
    useAuthStore.getState().clearSession();
  });

  it("stores and clears session", () => {
    useAuthStore.getState().setSession({
      accessToken: "abc",
      tokenType: "Bearer",
      expiresAt: "2999-01-01T00:00:00Z",
      refreshExpiresAt: "2999-01-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    });

    expect(useAuthStore.getState().session?.accessToken).toBe("abc");
    expect(isAuthenticated()).toBe(true);

    useAuthStore.getState().clearSession();
    expect(useAuthStore.getState().session).toBeNull();
    expect(isAuthenticated()).toBe(false);
  });

  it("returns null access token when no session is present", () => {
    expect(getAccessToken()).toBeNull();
  });

  it("returns access token when session is present", () => {
    useAuthStore.getState().setSession({
      accessToken: "token-xyz",
      tokenType: "Bearer",
      expiresAt: "2999-01-01T00:00:00Z",
      refreshExpiresAt: "2999-01-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    });

    expect(getAccessToken()).toBe("token-xyz");
  });

  it("treats expired sessions as unauthenticated", () => {
    useAuthStore.getState().setSession({
      accessToken: "expired-token",
      tokenType: "Bearer",
      expiresAt: "2000-01-01T00:00:00Z",
      refreshExpiresAt: "2000-01-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    });

    expect(isAuthenticated()).toBe(false);
  });
});
