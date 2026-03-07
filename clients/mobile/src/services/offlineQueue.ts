import { getVoiceForgeClient } from "./voiceforge";
import { loadOfflineQueue, saveOfflineQueue } from "../storage";


export interface OfflineFlushResult {
  delivered: number;
  remaining: number;
}

export async function flushOfflineQueue(): Promise<OfflineFlushResult> {
  const queue = await loadOfflineQueue();
  if (queue.length === 0) {
    return { delivered: 0, remaining: 0 };
  }

  const client = getVoiceForgeClient();
  const remaining = [...queue];
  let delivered = 0;

  while (remaining.length > 0) {
    const item = remaining[0];
    try {
      await client.sendConversationTurn({
        conversation_id: item.conversationId ?? undefined,
        message: item.message,
      });
      remaining.shift();
      delivered += 1;
    } catch {
      break;
    }
  }

  await saveOfflineQueue(remaining);
  return { delivered, remaining: remaining.length };
}
