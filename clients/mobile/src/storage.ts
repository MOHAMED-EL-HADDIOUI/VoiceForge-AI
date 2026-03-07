import AsyncStorage from "@react-native-async-storage/async-storage";

import type { ChatMessage, ConversationPreview, PendingQueueItem } from "./types";


const PREVIEWS_KEY = "voiceforge.mobile.conversation.previews";
const OFFLINE_QUEUE_KEY = "voiceforge.mobile.offline.queue";


function messagesKey(conversationId: string): string {
  return `voiceforge.mobile.conversation.${conversationId}.messages`;
}

function parseJson<T>(raw: string | null, fallback: T): T {
  if (!raw) {
    return fallback;
  }
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export async function loadConversationPreviews(): Promise<ConversationPreview[]> {
  const parsed = parseJson<unknown[]>(await AsyncStorage.getItem(PREVIEWS_KEY), []);
  return parsed
    .filter((item): item is ConversationPreview => {
      return (
        item !== null &&
        typeof item === "object" &&
        typeof (item as ConversationPreview).conversationId === "string" &&
        typeof (item as ConversationPreview).title === "string" &&
        typeof (item as ConversationPreview).updatedAt === "string"
      );
    })
    .slice(0, 200);
}

export async function saveConversationPreviews(previews: ConversationPreview[]): Promise<void> {
  await AsyncStorage.setItem(PREVIEWS_KEY, JSON.stringify(previews.slice(0, 200)));
}

export async function upsertConversationPreview(
  preview: ConversationPreview,
): Promise<ConversationPreview[]> {
  const current = await loadConversationPreviews();
  const next = [preview, ...current.filter((item) => item.conversationId !== preview.conversationId)];
  await saveConversationPreviews(next);
  return next;
}

export async function loadConversationMessages(conversationId: string): Promise<ChatMessage[]> {
  const parsed = parseJson<unknown[]>(await AsyncStorage.getItem(messagesKey(conversationId)), []);
  return parsed
    .filter((item): item is ChatMessage => {
      return (
        item !== null &&
        typeof item === "object" &&
        typeof (item as ChatMessage).id === "string" &&
        typeof (item as ChatMessage).role === "string" &&
        typeof (item as ChatMessage).text === "string" &&
        typeof (item as ChatMessage).timestamp === "string"
      );
    })
    .slice(-400);
}

export async function saveConversationMessages(
  conversationId: string,
  messages: ChatMessage[],
): Promise<void> {
  await AsyncStorage.setItem(messagesKey(conversationId), JSON.stringify(messages.slice(-400)));
}

export async function loadOfflineQueue(): Promise<PendingQueueItem[]> {
  const parsed = parseJson<unknown[]>(await AsyncStorage.getItem(OFFLINE_QUEUE_KEY), []);
  return parsed
    .filter((item): item is PendingQueueItem => {
      return (
        item !== null &&
        typeof item === "object" &&
        typeof (item as PendingQueueItem).id === "string" &&
        typeof (item as PendingQueueItem).message === "string" &&
        typeof (item as PendingQueueItem).createdAt === "string" &&
        ((item as PendingQueueItem).conversationId === null ||
          typeof (item as PendingQueueItem).conversationId === "string")
      );
    })
    .slice(0, 500);
}

export async function saveOfflineQueue(items: PendingQueueItem[]): Promise<void> {
  await AsyncStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(items.slice(0, 500)));
}

export async function enqueueOfflineMessage(
  item: Omit<PendingQueueItem, "id" | "createdAt">,
): Promise<void> {
  const queue = await loadOfflineQueue();
  queue.push({
    id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    conversationId: item.conversationId,
    message: item.message,
    createdAt: new Date().toISOString(),
  });
  await saveOfflineQueue(queue);
}
