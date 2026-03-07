import { describe, expect, it } from "vitest";

describe("mock API handlers", () => {
  it("handles login success and failure", async () => {
    const okResponse = await fetch("http://localhost:8000/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "user@voiceforge.ai", password: "password123" }),
    });
    expect(okResponse.status).toBe(200);
    const okPayload = await okResponse.json();
    expect(okPayload.access_token).toBe("token-123");

    const failResponse = await fetch("http://localhost:8000/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "wrong@voiceforge.ai", password: "wrong" }),
    });
    expect(failResponse.status).toBe(401);
    const failPayload = await failResponse.json();
    expect(failPayload.detail).toBe("invalid credentials");
  });

  it("handles register, refresh, and logout routes", async () => {
    const registerResponse = await fetch("http://localhost:8000/v1/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "new@voiceforge.ai", password: "password123" }),
    });
    expect(registerResponse.status).toBe(201);
    const registerPayload = await registerResponse.json();
    expect(registerPayload.access_token).toBe("token-register");

    const refreshResponse = await fetch("http://localhost:8000/v1/auth/refresh", { method: "POST" });
    expect(refreshResponse.status).toBe(200);
    const refreshPayload = await refreshResponse.json();
    expect(refreshPayload.access_token).toBe("token-refresh");

    const logoutResponse = await fetch("http://localhost:8000/v1/auth/logout", { method: "POST" });
    expect(logoutResponse.status).toBe(200);
    const logoutPayload = await logoutResponse.json();
    expect(logoutPayload.ok).toBe(true);
  });

  it("serves conversation list, detail, turn, and delete endpoints", async () => {
    const listResponse = await fetch("http://localhost:8000/v1/conversations");
    expect(listResponse.status).toBe(200);
    const listPayload = await listResponse.json();
    expect(listPayload).toEqual({ conversations: [] });

    const detailResponse = await fetch("http://localhost:8000/v1/conversations/c1");
    expect(detailResponse.status).toBe(200);
    const detailPayload = await detailResponse.json();
    expect(detailPayload.conversation_id).toBe("c1");
    expect(detailPayload.turns).toEqual([]);

    const turnResponse = await fetch("http://localhost:8000/v1/conversations/turn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "hello" }),
    });
    expect(turnResponse.status).toBe(200);
    const turnPayload = await turnResponse.json();
    expect(turnPayload.response_text).toBe("hello");
    expect(turnPayload.trace_id).toBe("trace-1");

    const deleteResponse = await fetch("http://localhost:8000/v1/conversations/c42", {
      method: "DELETE",
    });
    expect(deleteResponse.status).toBe(200);
    const deletePayload = await deleteResponse.json();
    expect(deletePayload).toEqual({ ok: true, conversation_id: "c42" });
  });
});
