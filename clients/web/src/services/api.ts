import { env } from "@/lib/env";

export interface SSEStreamOptions {
  body: Record<string, unknown>;
  signal?: AbortSignal;
  maxReconnectAttempts?: number;
  reconnectBaseDelayMs?: number;
  onToken: (token: string) => void;
  onDone: () => void;
  onError: (error: Error) => void;
}

function parseDataLine(line: string): string | null {
  if (!line.startsWith("data:")) return null;
  return line.slice(5).trim();
}

async function consumeSSE(response: Response, options: SSEStreamOptions): Promise<void> {
  if (!response.body) throw new Error("Streaming response body is missing");

  const decoder = new TextDecoder();
  const reader = response.body.getReader();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const lines = part.split("\n");
      for (const line of lines) {
        const data = parseDataLine(line.trim());
        if (!data) continue;
        if (data === "[DONE]") {
          options.onDone();
          return;
        }

        const payload = JSON.parse(data) as {
          choices?: Array<{ delta?: { content?: string } }>;
          error?: { message?: string };
        };
        if (payload.error?.message) {
          throw new Error(payload.error.message);
        }

        const token = payload.choices?.[0]?.delta?.content;
        if (typeof token === "string" && token.length > 0) {
          options.onToken(token);
        }
      }
    }
  }
}

export async function streamChatCompletionsSSE(options: SSEStreamOptions): Promise<void> {
  const maxReconnectAttempts = options.maxReconnectAttempts ?? 3;
  const reconnectBaseDelayMs = options.reconnectBaseDelayMs ?? 500;

  for (let attempt = 0; attempt <= maxReconnectAttempts; attempt += 1) {
    try {
      const response = await fetch(`${env.apiBaseUrl}/v1/chat/completions`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({ ...options.body, stream: true }),
        signal: options.signal,
      });

      if (!response.ok) {
        throw new Error(`Streaming request failed with status ${response.status}`);
      }

      await consumeSSE(response, options);
      return;
    } catch (error) {
      if (attempt >= maxReconnectAttempts) {
        options.onError(error instanceof Error ? error : new Error("Streaming request failed"));
        return;
      }

      const delay = reconnectBaseDelayMs * 2 ** attempt;
      await new Promise((resolve) => setTimeout(resolve, delay));
    }
  }
}
