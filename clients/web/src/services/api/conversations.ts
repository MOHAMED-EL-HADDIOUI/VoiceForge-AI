import { apiClient } from "@/services/api/client";
import type {
  ConversationSummary,
  ConversationTurnRequest,
  ConversationTurnResponse,
  Message,
} from "@/types/chat";

interface ConversationSessionResponse {
  conversation_id: string;
  turns: Array<{ role: Message["role"]; text: string; timestamp: string }>;
}

export async function listConversations(limit = 50): Promise<ConversationSummary[]> {
  const response = await apiClient.get<{ conversations: ConversationSummary[] }>(`/v1/conversations?limit=${limit}`);
  return response.data.conversations;
}

export async function getConversation(conversationId: string): Promise<Message[]> {
  const response = await apiClient.get<ConversationSessionResponse>(`/v1/conversations/${conversationId}`);
  return response.data.turns.map((turn, index) => ({
    id: `${turn.timestamp}-${index}`,
    role: turn.role,
    content: turn.text,
    createdAt: turn.timestamp,
  }));
}

export async function sendConversationTurn(
  payload: ConversationTurnRequest,
): Promise<ConversationTurnResponse> {
  const response = await apiClient.post<ConversationTurnResponse>("/v1/conversations/turn", payload);
  return response.data;
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await apiClient.delete(`/v1/conversations/${conversationId}`);
}

export async function updateConversationTitle(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  const response = await apiClient.patch<ConversationSummary>(`/v1/conversations/${conversationId}`, { title });
  return response.data;
}

export interface SearchResult {
  conversation_id: string;
  title: string;
  updated_at: string;
}

export interface SearchResponse {
  conversations: SearchResult[];
  query: string;
  total: number;
}

export async function searchConversations(query: string, limit = 20): Promise<SearchResponse> {
  const response = await apiClient.get<SearchResponse>(`/v1/conversations/search?q=${encodeURIComponent(query)}&limit=${limit}`);
  return response.data;
}
