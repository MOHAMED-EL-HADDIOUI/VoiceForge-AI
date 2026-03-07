export type MessageRole = "user" | "assistant" | "system";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  text: string;
  timestamp: string;
}

export interface ConversationPreview {
  conversationId: string;
  title: string;
  updatedAt: string;
}

export interface PendingQueueItem {
  id: string;
  conversationId: string | null;
  message: string;
  createdAt: string;
}
