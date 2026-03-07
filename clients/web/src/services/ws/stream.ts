import { env } from "@/lib/env";
import { getAccessToken } from "@/store/auth-store";
import type { StreamEvent } from "@/types/chat";

import { toWebSocketBaseUrl } from "@/services/api/client";

interface StreamConversationOptions {
  conversationId: string;
  message: string;
  requestId: string;
  preferredModels?: Record<string, string>;
  voiceProfileId?: string;
  switchingStrategy?: "gradual" | "immediate" | "next_turn" | "ab_test";
  onEvent: (event: StreamEvent) => void;
  onError: (error: Error) => void;
  onClose: () => void;
}

function parseEvent(raw: unknown): StreamEvent | null {
  if (!raw || typeof raw !== "object") return null;
  const candidate = raw as Partial<StreamEvent> & { [key: string]: unknown };
  if (candidate.event === "start" && typeof candidate.conversation_id === "string") return candidate as StreamEvent;
  if (candidate.event === "chunk" && typeof candidate.token === "string") return candidate as StreamEvent;
  if (candidate.event === "audio" && typeof candidate.chunk === "string") return candidate as StreamEvent;
  if (candidate.event === "end" && typeof candidate.conversation_id === "string") return candidate as StreamEvent;
  if (candidate.event === "error" && typeof candidate.detail === "string") return candidate as StreamEvent;
  return null;
}

export function streamConversation(options: StreamConversationOptions): () => void {
  const wsBaseUrl = toWebSocketBaseUrl(env.apiBaseUrl);
  const url = new URL(`${wsBaseUrl}/v1/stream/${encodeURIComponent(options.conversationId)}`);

  const token = getAccessToken();
  if (token) {
    url.searchParams.set("access_token", token);
  }
  if (env.apiKey) url.searchParams.set("api_key", env.apiKey);
  if (env.apiKeyId) url.searchParams.set("api_key_id", env.apiKeyId);

  const socket = new WebSocket(url.toString());
  let closed = false;

  socket.onopen = () => {
    socket.send(
      JSON.stringify({
        message: options.message,
        request_id: options.requestId,
        preferred_models: options.preferredModels,
        voice_profile_id: options.voiceProfileId,
        switching_strategy: options.switchingStrategy ?? "gradual",
      }),
    );
  };

  socket.onmessage = (event) => {
    try {
      const parsed = parseEvent(JSON.parse(event.data));
      if (!parsed) {
        options.onError(new Error("Invalid stream payload"));
        return;
      }
      options.onEvent(parsed);
    } catch {
      options.onError(new Error("Failed to parse stream payload"));
    }
  };

  socket.onerror = () => {
    options.onError(new Error("WebSocket stream failed"));
  };

  socket.onclose = () => {
    if (closed) return;
    closed = true;
    options.onClose();
  };

  return () => {
    if (closed) return;
    closed = true;
    if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
      socket.close();
    }
    options.onClose();
  };
}
