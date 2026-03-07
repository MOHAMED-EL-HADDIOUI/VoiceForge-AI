import { describe, expect, it, vi } from "vitest";

import { createVoiceForgeClient, type TokenSnapshot, type TokenStorage } from "../src";

class TestTokenStorage implements TokenStorage {
  private tokens: TokenSnapshot | null;

  constructor(tokens: TokenSnapshot | null) {
    this.tokens = tokens;
  }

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

describe("streamConversation", () => {
  it("opens a websocket and sends the initial payload", () => {
    const sentFrames: string[] = [];
    let createdUrl = "";

    class MockWebSocket {
      static OPEN = 1;
      static CONNECTING = 0;

      readonly readyState = MockWebSocket.OPEN;
      onopen: (() => void) | null = null;
      onmessage: ((event: { data: string }) => void) | null = null;
      onerror: (() => void) | null = null;
      onclose: (() => void) | null = null;

      constructor(url: string) {
        createdUrl = url;
        queueMicrotask(() => this.onopen?.());
      }

      send(frame: string): void {
        sentFrames.push(frame);
      }

      close(): void {
        this.onclose?.();
      }
    }

    const originalWebSocket = globalThis.WebSocket;
    // @ts-expect-error test override
    globalThis.WebSocket = MockWebSocket;

    const onEvent = vi.fn();
    const onClose = vi.fn();
    const client = createVoiceForgeClient({
      baseUrl: "http://voiceforge.test",
      tokenStorage: new TestTokenStorage({ accessToken: "token-abc" }),
      maxRetries: 0,
    });

    const stop = client.streamConversation({
      conversationId: "conv-1",
      message: "Hello",
      requestId: "request-1",
      onEvent,
      onClose,
    });

    return new Promise<void>((resolve) => {
      setTimeout(() => {
        expect(createdUrl).toContain("ws://voiceforge.test/v1/stream/conv-1");
        expect(createdUrl).toContain("access_token=token-abc");

        const payload = JSON.parse(sentFrames[0] ?? "{}");
        expect(payload.message).toBe("Hello");
        expect(payload.request_id).toBe("request-1");

        stop();
        expect(onClose).toHaveBeenCalled();
        expect(onEvent).not.toHaveBeenCalled();

        globalThis.WebSocket = originalWebSocket;
        resolve();
      }, 0);
    });
  });
});
