import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";

import { AUTH_EXPIRED_EVENT } from "@/lib/auth-events";
import { env } from "@/lib/env";
import { apiClient, toWebSocketBaseUrl } from "@/services/api/client";
import { useAuthStore } from "@/store/auth-store";
import { usePreferencesStore } from "@/store/preferences-store";
import { server } from "@/test/mocks/server";

const seededSession = {
  accessToken: "existing-token",
  tokenType: "Bearer",
  expiresAt: "2999-01-01T00:00:00Z",
  refreshExpiresAt: "2999-01-02T00:00:00Z",
  user: { email: "user@voiceforge.ai" },
} as const;

const refreshPayload = {
  access_token: "token-refresh",
  token_type: "Bearer",
  expires_at: "2999-01-01T00:00:00Z",
  refresh_expires_at: "2999-01-02T00:00:00Z",
  user: { email: "user@voiceforge.ai" },
} as const;

const envDefaults = {
  requireAuth: env.requireAuth,
  apiKey: env.apiKey,
  apiKeyId: env.apiKeyId,
} as const;

describe("api client helpers", () => {
  it("converts http to ws", () => {
    expect(toWebSocketBaseUrl("http://localhost:8000")).toBe("ws://localhost:8000");
  });

  it("converts https to wss", () => {
    expect(toWebSocketBaseUrl("https://example.com")).toBe("wss://example.com");
  });

  it("removes trailing slashes before protocol conversion", () => {
    expect(toWebSocketBaseUrl("https://example.com///")).toBe("wss://example.com");
  });

  it("returns non-http values unchanged except trailing slash trim", () => {
    expect(toWebSocketBaseUrl("ws://example.com///")).toBe("ws://example.com");
    expect(toWebSocketBaseUrl("example.com/path/")).toBe("example.com/path");
  });
});

describe("api client interceptors", () => {
  beforeEach(() => {
    env.requireAuth = envDefaults.requireAuth;
    env.apiKey = envDefaults.apiKey;
    env.apiKeyId = envDefaults.apiKeyId;
    useAuthStore.setState({ session: null, hydrationComplete: true });
    usePreferencesStore.setState((state) => ({ ...state, apiKeyOverride: "" }));
    document.cookie = "csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  afterEach(() => {
    env.requireAuth = envDefaults.requireAuth;
    env.apiKey = envDefaults.apiKey;
    env.apiKeyId = envDefaults.apiKeyId;
    useAuthStore.setState({ session: null, hydrationComplete: true });
    usePreferencesStore.setState((state) => ({ ...state, apiKeyOverride: "" }));
    document.cookie = "csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  it("injects auth, csrf, and api-key headers (with override precedence)", async () => {
    env.apiKey = "env-api-key";
    env.apiKeyId = "key-id-1";
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });
    usePreferencesStore.setState((state) => ({ ...state, apiKeyOverride: "  override-key  " }));
    document.cookie = "csrf_token=token%20value; path=/";

    let authorization = "";
    let csrfToken = "";
    let apiKey = "";
    let apiKeyId = "";

    server.use(
      http.get("http://localhost:8000/v1/test/headers", ({ request }) => {
        authorization = request.headers.get("authorization") ?? "";
        csrfToken = request.headers.get("x-csrf-token") ?? "";
        apiKey = request.headers.get("x-api-key") ?? "";
        apiKeyId = request.headers.get("x-api-key-id") ?? "";
        return HttpResponse.json({ ok: true });
      }),
    );

    const response = await apiClient.get<{ ok: boolean }>("/v1/test/headers");
    expect(response.data.ok).toBe(true);
    expect(authorization).toBe("Bearer existing-token");
    expect(csrfToken).toBe("token value");
    expect(apiKey).toBe("override-key");
    expect(apiKeyId).toBe("key-id-1");
  });

  it("refreshes on 401 and retries with updated bearer token", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let protectedCalls = 0;
    let refreshCalls = 0;

    server.use(
      http.get("http://localhost:8000/v1/test/protected", ({ request }) => {
        protectedCalls += 1;
        const authorization = request.headers.get("authorization");
        if (authorization === "Bearer refreshed-token") {
          return HttpResponse.json({ ok: true });
        }
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ ...refreshPayload, access_token: "refreshed-token" });
      }),
    );

    const response = await apiClient.get<{ ok: boolean }>("/v1/test/protected");
    expect(response.data.ok).toBe(true);
    expect(protectedCalls).toBe(2);
    expect(refreshCalls).toBe(1);
    expect(useAuthStore.getState().session?.accessToken).toBe("refreshed-token");
  });

  it("deduplicates refresh requests across concurrent 401 responses", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let protectedCalls = 0;
    let refreshCalls = 0;

    server.use(
      http.get("http://localhost:8000/v1/test/concurrent", ({ request }) => {
        protectedCalls += 1;
        const authorization = request.headers.get("authorization");
        if (authorization === "Bearer dedup-token") {
          return HttpResponse.json({ ok: true });
        }
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
      http.post("http://localhost:8000/v1/auth/refresh", async () => {
        refreshCalls += 1;
        await new Promise((resolve) => setTimeout(resolve, 40));
        return HttpResponse.json({ ...refreshPayload, access_token: "dedup-token" });
      }),
    );

    const [left, right] = await Promise.all([
      apiClient.get<{ ok: boolean }>("/v1/test/concurrent"),
      apiClient.get<{ ok: boolean }>("/v1/test/concurrent"),
    ]);

    expect(left.data.ok).toBe(true);
    expect(right.data.ok).toBe(true);
    expect(refreshCalls).toBe(1);
    expect(protectedCalls).toBe(4);
  });

  it("clears session and dispatches auth-expired when refresh fails", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let refreshCalls = 0;
    let authExpiredEvents = 0;
    const onExpired = () => {
      authExpiredEvents += 1;
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);

    server.use(
      http.get("http://localhost:8000/v1/test/refresh-failure", () =>
        HttpResponse.json({ detail: "Unauthorized" }, { status: 401 }),
      ),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
    );

    await expect(apiClient.get("/v1/test/refresh-failure")).rejects.toBeTruthy();
    expect(refreshCalls).toBe(1);
    expect(authExpiredEvents).toBe(1);
    expect(useAuthStore.getState().session).toBeNull();

    window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  });

  it("avoids refresh when auth requirement is disabled", async () => {
    env.requireAuth = false;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let refreshCalls = 0;

    server.use(
      http.get("http://localhost:8000/v1/test/no-auth-refresh", () =>
        HttpResponse.json({ detail: "Unauthorized" }, { status: 401 }),
      ),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json(refreshPayload);
      }),
    );

    await expect(apiClient.get("/v1/test/no-auth-refresh")).rejects.toBeTruthy();
    expect(refreshCalls).toBe(0);
    expect(useAuthStore.getState().session?.accessToken).toBe("existing-token");
  });

  it("does not refresh for direct refresh endpoint failures", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let refreshCalls = 0;

    server.use(
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
    );

    await expect(apiClient.post("/v1/auth/refresh")).rejects.toBeTruthy();
    expect(refreshCalls).toBe(1);
    expect(useAuthStore.getState().session?.accessToken).toBe("existing-token");
  });

  it("does not refresh for register 401 failures", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let refreshCalls = 0;

    server.use(
      http.post("http://localhost:8000/v1/auth/register", () =>
        HttpResponse.json({ detail: "Unauthorized" }, { status: 401 }),
      ),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json(refreshPayload);
      }),
    );

    await expect(apiClient.post("/v1/auth/register", { email: "a@b.c", password: "x" })).rejects.toBeTruthy();
    expect(refreshCalls).toBe(0);
    expect(useAuthStore.getState().session?.accessToken).toBe("existing-token");
  });

  it("does not loop indefinitely when retried request is still unauthorized", async () => {
    env.requireAuth = true;
    useAuthStore.setState({ session: seededSession, hydrationComplete: true });

    let refreshCalls = 0;
    let protectedCalls = 0;
    let authExpiredEvents = 0;
    const onExpired = () => {
      authExpiredEvents += 1;
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);

    server.use(
      http.get("http://localhost:8000/v1/test/retry-unauthorized", () => {
        protectedCalls += 1;
        return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
      }),
      http.post("http://localhost:8000/v1/auth/refresh", () => {
        refreshCalls += 1;
        return HttpResponse.json({ ...refreshPayload, access_token: "retry-token" });
      }),
    );

    await expect(apiClient.get("/v1/test/retry-unauthorized")).rejects.toBeTruthy();
    expect(refreshCalls).toBe(1);
    expect(protectedCalls).toBe(2);
    expect(authExpiredEvents).toBe(1);
    expect(useAuthStore.getState().session).toBeNull();

    window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  });
});
