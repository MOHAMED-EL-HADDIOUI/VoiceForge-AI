import { afterEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";

import { AUTH_EXPIRED_EVENT } from "@/lib/auth-events";
import { login, register } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";
import { server } from "@/test/mocks/server";

const seededSession = {
  accessToken: "existing-token",
  tokenType: "Bearer",
  expiresAt: "2999-01-01T00:00:00Z",
  refreshExpiresAt: "2999-01-02T00:00:00Z",
  user: { email: "user@voiceforge.ai" },
} as const;

describe("auth api behavior", () => {
  afterEach(() => {
    useAuthStore.setState({ session: null, hydrationComplete: true });
  });

  it("does not trigger refresh or auth-expired flow on login 401", async () => {
    let refreshCalls = 0;
    let authExpiredEvents = 0;
    const onExpired = () => {
      authExpiredEvents += 1;
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    server.use(
      http.post("http://localhost:8000/v1/auth/login", () =>
        HttpResponse.json({ detail: "Invalid credentials" }, { status: 401 }),
      ),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
    );

    await expect(login({ email: "wrong@voiceforge.ai", password: "wrong-pass" })).rejects.toBeTruthy();
    expect(refreshCalls).toBe(0);
    expect(authExpiredEvents).toBe(0);
    expect(useAuthStore.getState().session?.accessToken).toBe("existing-token");

    window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  });

  it("does not trigger refresh or auth-expired flow on register conflict", async () => {
    let refreshCalls = 0;
    let authExpiredEvents = 0;
    const onExpired = () => {
      authExpiredEvents += 1;
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    server.use(
      http.post("http://localhost:8000/v1/auth/register", () =>
        HttpResponse.json({ detail: "User already exists" }, { status: 409 }),
      ),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
    );

    await expect(register({ email: "user@voiceforge.ai", password: "password123" })).rejects.toBeTruthy();
    expect(refreshCalls).toBe(0);
    expect(authExpiredEvents).toBe(0);
    expect(useAuthStore.getState().session?.accessToken).toBe("existing-token");

    window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  });
});
