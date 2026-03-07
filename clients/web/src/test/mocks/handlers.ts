import { http, HttpResponse } from "msw";

export const handlers = [
  http.post("http://localhost:8000/v1/auth/login", async ({ request }) => {
    const payload = (await request.json()) as { email: string; password: string };
    if (payload.email === "user@voiceforge.ai" && payload.password === "password123") {
      return HttpResponse.json({
        access_token: "token-123",
        token_type: "Bearer",
        expires_at: "2999-01-01T00:00:00Z",
        refresh_expires_at: "2999-01-02T00:00:00Z",
        user: { email: payload.email },
      });
    }
    return HttpResponse.json({ detail: "invalid credentials" }, { status: 401 });
  }),
  http.post("http://localhost:8000/v1/auth/register", async ({ request }) => {
    const payload = (await request.json()) as { email: string; password: string };
    return HttpResponse.json(
      {
        access_token: "token-register",
        token_type: "Bearer",
        expires_at: "2999-01-01T00:00:00Z",
        refresh_expires_at: "2999-01-02T00:00:00Z",
        user: { email: payload.email },
      },
      { status: 201 },
    );
  }),
  http.post("http://localhost:8000/v1/auth/logout", () => HttpResponse.json({ ok: true })),
  http.post("http://localhost:8000/v1/auth/refresh", () =>
    HttpResponse.json({
      access_token: "token-refresh",
      token_type: "Bearer",
      expires_at: "2999-01-01T00:00:00Z",
      refresh_expires_at: "2999-01-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    }),
  ),
  http.get("http://localhost:8000/v1/conversations", () =>
    HttpResponse.json({ conversations: [] }),
  ),
  http.get("http://localhost:8000/v1/conversations/:conversationId", () =>
    HttpResponse.json({ conversation_id: "c1", turns: [] }),
  ),
  http.post("http://localhost:8000/v1/conversations/turn", () =>
    HttpResponse.json({
      conversation_id: "c1",
      response_text: "hello",
      latency_ms: 120,
      trace_id: "trace-1",
    }),
  ),
  http.delete("http://localhost:8000/v1/conversations/:conversationId", ({ params }) =>
    HttpResponse.json({
      ok: true,
      conversation_id: String(params.conversationId),
    }),
  ),
];
