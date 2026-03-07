import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { createVoiceForgeClient, type TokenSnapshot, type TokenStorage } from "../src";
import { server } from "./setup";

class TestTokenStorage implements TokenStorage {
  private tokens: TokenSnapshot | null = null;

  get(): TokenSnapshot | null {
    return this.tokens;
  }

  set(tokens: TokenSnapshot): void {
    this.tokens = tokens;
  }

  clear(): void {
    this.tokens = null;
  }
}

describe("VoiceForgeClient", () => {
  it("persists tokens on login and sends bearer auth", async () => {
    const storage = new TestTokenStorage();
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      tokenStorage: storage,
    });

    server.use(
      http.post("http://voiceforge.test/v1/auth/login", () =>
        HttpResponse.json({
          access_token: "token-1",
          token_type: "Bearer",
          expires_at: "2030-01-01T00:00:00Z",
          refresh_expires_at: "2030-02-01T00:00:00Z",
          user: { email: "dev@voiceforge.ai" },
        }),
      ),
      http.get("http://voiceforge.test/v1/conversations", ({ request }) => {
        const authorization = request.headers.get("authorization");
        expect(authorization).toBe("Bearer token-1");
        return HttpResponse.json({ conversations: [] });
      }),
    );

    await client.login({ email: "dev@voiceforge.ai", password: "password123" });
    const response = await client.listConversations();

    expect(storage.get()?.accessToken).toBe("token-1");
    expect(response.conversations).toEqual([]);
  });

  it("refreshes once on 401 and retries", async () => {
    const storage = new TestTokenStorage();
    storage.set({ accessToken: "expired-token" });

    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      tokenStorage: storage,
      maxRetries: 0,
    });

    let callCount = 0;
    server.use(
      http.get("http://voiceforge.test/v1/conversations", ({ request }) => {
        callCount += 1;
        const authorization = request.headers.get("authorization");
        if (authorization === "Bearer expired-token") {
          return HttpResponse.json({ detail: "Unauthorized" }, { status: 401 });
        }
        return HttpResponse.json({ conversations: [{ conversation_id: "c1", title: "hello", updated_at: "2026-01-01T00:00:00Z" }] });
      }),
      http.post("http://voiceforge.test/v1/auth/refresh", () =>
        HttpResponse.json({
          access_token: "fresh-token",
          token_type: "Bearer",
          expires_at: "2030-01-01T00:00:00Z",
          refresh_expires_at: "2030-02-01T00:00:00Z",
          user: { email: "dev@voiceforge.ai" },
        }),
      ),
    );

    const response = await client.listConversations();

    expect(callCount).toBe(2);
    expect(storage.get()?.accessToken).toBe("fresh-token");
    expect(response.conversations[0]?.conversation_id).toBe("c1");
  });

  it("normalizes request_id on conversation turns", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
    });

    server.use(
      http.post("http://voiceforge.test/v1/conversations/turn", async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>;
        expect(body.message).toBe("hello");
        expect(body.request_id).toBe("req-turn-1");
        return HttpResponse.json({
          conversation_id: "conv-1",
          selected_models: {
            conversation: "personaplex-7b-v1",
            asr: "qwen3-asr-1.7b",
            tts: "voxtral-mini-realtime",
            switching_strategy: "gradual",
          },
          response_text: "ok",
          latency_ms: 10,
          trace_id: "trace-1",
        });
      }),
    );

    const response = await client.sendConversationTurn({
      message: "hello",
      request_id: "  req-turn-1  ",
    });
    expect(response.conversation_id).toBe("conv-1");
  });

  it("supports translation endpoints with org-scoped headers", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      orgId: "org-sdk-1",
    });

    server.use(
      http.get("http://voiceforge.test/v1/translation/languages", ({ request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-1");
        return HttpResponse.json({
          languages: { en: "English", fr: "French" },
          count: 2,
        });
      }),
      http.post("http://voiceforge.test/v1/translation/detect", async ({ request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-1");
        const body = (await request.json()) as Record<string, unknown>;
        expect(body.text).toBe("Bonjour");
        expect(body.conversation_id).toBe("conv-detect-1");
        return HttpResponse.json({
          language: "fr",
          confidence: 0.91,
          latency_ms: 4,
          conversation_id: "conv-detect-1",
        });
      }),
      http.post("http://voiceforge.test/v1/translation/translate", async ({ request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-1");
        const body = (await request.json()) as Record<string, unknown>;
        expect(body.source_lang).toBe("fr");
        expect(body.target_lang).toBe("en");
        expect(body.preserve_formatting).toBe(false);
        return HttpResponse.json({
          translated_text: "Hello",
          source_lang: "fr",
          target_lang: "en",
          cached: false,
          fallback: false,
          latency_ms: 6,
          conversation_id: "conv-translate-1",
        });
      }),
    );

    const languages = await client.listTranslationLanguages();
    const detected = await client.detectLanguage({
      text: "Bonjour",
      conversation_id: "conv-detect-1",
    });
    const translated = await client.translateText({
      text: "Bonjour",
      source_lang: "fr",
      target_lang: "en",
      preserve_formatting: false,
    });

    expect(languages.count).toBe(2);
    expect(languages.languages.fr).toBe("French");
    expect(detected.language).toBe("fr");
    expect(translated.translated_text).toBe("Hello");
  });

  it("supports voice cloning endpoints with typed responses", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      orgId: "org-sdk-2",
    });

    server.use(
      http.post("http://voiceforge.test/v1/voice-cloning/voices/clone", async ({ request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-2");
        const body = (await request.json()) as Record<string, unknown>;
        expect(body.display_name).toBe("SDK Voice");
        expect(body.language).toBe("en");
        return HttpResponse.json({
          voice_id: "voice-sdk-1",
          display_name: "SDK Voice",
          language: "en",
          model_id: "cloned-1234",
          embedding_dim: 512,
          created_at: "2026-01-01T00:00:00Z",
          fallback: false,
          latency_ms: 18,
        });
      }),
      http.get("http://voiceforge.test/v1/voice-cloning/voices", ({ request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-2");
        return HttpResponse.json({
          count: 1,
          items: [
            {
              voice_id: "voice-sdk-1",
              owner: "api:kid-owner",
              display_name: "SDK Voice",
              language: "en",
              created_at: "2026-01-01T00:00:00Z",
              metadata: { org_id: "org-sdk-2" },
            },
          ],
        });
      }),
      http.get("http://voiceforge.test/v1/voice-cloning/voices/:voiceId", ({ params, request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-2");
        expect(params.voiceId).toBe("voice-sdk-1");
        return HttpResponse.json({
          voice_id: "voice-sdk-1",
          owner: "api:kid-owner",
          display_name: "SDK Voice",
          language: "en",
          created_at: "2026-01-01T00:00:00Z",
          metadata: { org_id: "org-sdk-2" },
          embedding_dim: 512,
        });
      }),
      http.post("http://voiceforge.test/v1/voice-cloning/voices/:voiceId/synthesize", async ({ params, request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-2");
        expect(params.voiceId).toBe("voice-sdk-1");
        const body = (await request.json()) as Record<string, unknown>;
        expect(body.text).toBe("Speak now");
        expect(body.speed).toBe(1.1);
        return HttpResponse.json({
          voice_id: "voice-sdk-1",
          audio_b64: "AQID",
          audio_format: "wav",
          latency_ms: 22,
          conversation_id: "conv-voice-1",
        });
      }),
      http.delete("http://voiceforge.test/v1/voice-cloning/voices/:voiceId", ({ params, request }) => {
        expect(request.headers.get("x-org-id")).toBe("org-sdk-2");
        expect(params.voiceId).toBe("voice-sdk-1");
        return HttpResponse.json({ ok: true, voice_id: "voice-sdk-1" });
      }),
    );

    const cloned = await client.cloneVoice({
      display_name: "SDK Voice",
      audio_base64: "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=",
      language: "en",
      metadata: { sample: "sdk" },
    });
    const voices = await client.listClonedVoices();
    const voice = await client.getClonedVoice("voice-sdk-1");
    const synthesized = await client.synthesizeWithClonedVoice("voice-sdk-1", {
      text: "Speak now",
      speed: 1.1,
      pitch: 1.0,
    });
    const deleted = await client.deleteClonedVoice("voice-sdk-1");

    expect(cloned.voice_id).toBe("voice-sdk-1");
    expect(voices.count).toBe(1);
    expect(voice.voice_id).toBe("voice-sdk-1");
    expect(synthesized.audio_format).toBe("wav");
    expect(deleted.ok).toBe(true);
  });

  it("supports organization usage endpoint with period query", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      orgId: "org-sdk-usage",
    });

    server.use(
      http.get("http://voiceforge.test/v1/organizations/:orgId/usage", ({ params, request }) => {
        expect(params.orgId).toBe("org-sdk-usage");
        expect(request.headers.get("x-org-id")).toBe("org-sdk-usage");
        expect(new URL(request.url).searchParams.get("period")).toBe("week");
        return HttpResponse.json({
          org_id: "org-sdk-usage",
          generated_at: "2026-02-22T00:00:00Z",
          period: {
            name: "week",
            window_days: 7,
            start: "2026-02-15T00:00:00Z",
            end: "2026-02-22T00:00:00Z",
          },
          totals: {
            calls_period: 4,
            tokens_in_period: 14,
            tokens_out_period: 20,
            tokens_period: 34,
            cost_usd_period: 0.00008,
            conversations_period: 2,
            calls_today: 1,
            tokens_today: 8,
            conversations_total: 3,
          },
          members: {
            "api:kid-owner": {
              role: "owner",
              calls_period: 3,
              tokens_in_period: 9,
              tokens_out_period: 15,
              tokens_period: 24,
              cost_usd_period: 0.00006,
              conversations_period: 2,
              calls_today: 1,
              tokens_today: 6,
              conversations_total: 2,
              last_activity_at: "2026-02-22T00:00:00Z",
            },
          },
        });
      }),
    );

    const usage = await client.getOrganizationUsage("org-sdk-usage", { period: "week" });
    expect(usage.period.name).toBe("week");
    expect(usage.totals.tokens_period).toBe(34);
    expect(usage.members["api:kid-owner"]?.role).toBe("owner");
  });

  it("supports organization usage endpoint with custom date range query", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      orgId: "org-sdk-usage",
    });

    server.use(
      http.get("http://voiceforge.test/v1/organizations/:orgId/usage", ({ params, request }) => {
        const search = new URL(request.url).searchParams;
        expect(params.orgId).toBe("org-sdk-usage");
        expect(search.get("period")).toBe("day");
        expect(search.get("start")).toBe("2026-02-01");
        expect(search.get("end")).toBe("2026-02-07");
        return HttpResponse.json({
          org_id: "org-sdk-usage",
          generated_at: "2026-02-22T00:00:00Z",
          period: {
            name: "custom",
            window_days: 7,
            start: "2026-02-01T00:00:00Z",
            end: "2026-02-07T23:59:59.999999Z",
          },
          totals: {
            calls_period: 10,
            tokens_in_period: 44,
            tokens_out_period: 80,
            tokens_period: 124,
            cost_usd_period: 0.00032,
            conversations_period: 4,
            calls_today: 2,
            tokens_today: 12,
            conversations_total: 6,
          },
          members: {
            "api:kid-owner": {
              role: "owner",
              calls_period: 10,
              tokens_in_period: 44,
              tokens_out_period: 80,
              tokens_period: 124,
              cost_usd_period: 0.00032,
              conversations_period: 4,
              calls_today: 2,
              tokens_today: 12,
              conversations_total: 6,
              last_activity_at: "2026-02-22T00:00:00Z",
            },
          },
        });
      }),
    );

    const usage = await client.getOrganizationUsage("org-sdk-usage", {
      start: "2026-02-01",
      end: "2026-02-07",
    });
    expect(usage.period.name).toBe("custom");
    expect(usage.period.window_days).toBe(7);
  });

  it("validates organization usage custom range before network calls", async () => {
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
    });

    await expect(
      client.getOrganizationUsage("org-sdk-usage", { start: "2026-02-01" }),
    ).rejects.toMatchObject({
      message: "start and end must be provided together",
    });
    await expect(
      client.getOrganizationUsage("org-sdk-usage", {
        start: "2026-02-10",
        end: "2026-02-01",
      }),
    ).rejects.toMatchObject({
      message: "end must be on or after start",
    });
  });
});
