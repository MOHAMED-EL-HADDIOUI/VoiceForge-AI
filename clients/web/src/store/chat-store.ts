import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import type { Conversation, Message } from "@/types/chat";

interface ChatState {
  conversations: Record<string, Conversation>;
  orderedConversationIds: string[];
  activeConversationId: string | null;
  search: string;
  setSearch: (value: string) => void;
  upsertConversationSummary: (summary: { id: string; title: string; updatedAt: string }) => void;
  createConversation: (seedMessage?: Message) => string;
  deleteConversation: (conversationId: string) => void;
  setActiveConversation: (conversationId: string) => void;
  appendMessage: (conversationId: string, message: Message) => void;
  appendAssistantToken: (conversationId: string, messageId: string, token: string) => void;
  finalizeStreamingMessage: (conversationId: string, messageId: string) => void;
  updateMessage: (conversationId: string, messageId: string, content: string) => void;
  deleteMessage: (conversationId: string, messageId: string) => void;
  setConversationMessages: (conversationId: string, messages: Message[]) => void;
  increaseVisibleCount: (conversationId: string, amount: number) => void;
}

function createConversationTitle(seedMessage?: Message): string {
  if (!seedMessage?.content) return "New Conversation";
  const trimmed = seedMessage.content.trim();
  if (!trimmed) return "New Conversation";
  return trimmed.length > 40 ? `${trimmed.slice(0, 40)}...` : trimmed;
}

function upsertConversation(
  state: ChatState,
  conversationId: string,
  updater: (conversation: Conversation) => Conversation,
): Pick<ChatState, "conversations" | "orderedConversationIds" | "activeConversationId"> {
  const existing = state.conversations[conversationId];
  const fallback: Conversation = {
    id: conversationId,
    title: "New Conversation",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    messages: [],
    visibleCount: 30,
  };
  const nextConversation = updater(existing ?? fallback);
  return {
    activeConversationId: conversationId,
    conversations: {
      ...state.conversations,
      [conversationId]: nextConversation,
    },
    orderedConversationIds: state.orderedConversationIds.includes(conversationId)
      ? state.orderedConversationIds
      : [conversationId, ...state.orderedConversationIds],
  };
}

export const useChatStore = create<ChatState>()(
  persist(
    (set) => ({
      conversations: {},
      orderedConversationIds: [],
      activeConversationId: null,
      search: "",
      setSearch: (value) => set({ search: value }),
      upsertConversationSummary: ({ id, title, updatedAt }) =>
        set((state) => {
          const existing = state.conversations[id];
          const next: Conversation = existing ?? {
            id,
            title,
            createdAt: updatedAt,
            updatedAt,
            messages: [],
            visibleCount: 30,
          };
          return {
            conversations: {
              ...state.conversations,
              [id]: {
                ...next,
                title,
                updatedAt,
              },
            },
            orderedConversationIds: state.orderedConversationIds.includes(id)
              ? state.orderedConversationIds
              : [id, ...state.orderedConversationIds],
          };
        }),
      createConversation: (seedMessage) => {
        const id = crypto.randomUUID();
        const now = new Date().toISOString();
        const conversation: Conversation = {
          id,
          title: createConversationTitle(seedMessage),
          createdAt: now,
          updatedAt: now,
          messages: seedMessage ? [seedMessage] : [],
          visibleCount: 30,
        };
        set((state) => ({
          conversations: {
            ...state.conversations,
            [id]: conversation,
          },
          orderedConversationIds: [id, ...state.orderedConversationIds],
          activeConversationId: id,
        }));
        return id;
      },
      deleteConversation: (conversationId) =>
        set((state) => {
          const conversations = { ...state.conversations };
          delete conversations[conversationId];
          const orderedConversationIds = state.orderedConversationIds.filter((id) => id !== conversationId);
          return {
            conversations,
            orderedConversationIds,
            activeConversationId: orderedConversationIds[0] ?? null,
          };
        }),
      setActiveConversation: (conversationId) => set({ activeConversationId: conversationId }),
      appendMessage: (conversationId, message) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => {
            const messages = [...conversation.messages, message];
            const firstUserMessage = messages.find((entry) => entry.role === "user");
            return {
              ...conversation,
              title: firstUserMessage ? createConversationTitle(firstUserMessage) : conversation.title,
              messages,
              updatedAt: new Date().toISOString(),
              visibleCount: Math.max(conversation.visibleCount, messages.length),
            };
          }),
        ),
      appendAssistantToken: (conversationId, messageId, token) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            updatedAt: new Date().toISOString(),
            messages: conversation.messages.map((message) =>
              message.id === messageId
                ? { ...message, content: `${message.content}${token}`, streaming: true }
                : message,
            ),
          })),
        ),
      finalizeStreamingMessage: (conversationId, messageId) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.map((message) =>
              message.id === messageId ? { ...message, streaming: false } : message,
            ),
            updatedAt: new Date().toISOString(),
          })),
        ),
      updateMessage: (conversationId, messageId, content) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.map((message) =>
              message.id === messageId ? { ...message, content } : message,
            ),
            updatedAt: new Date().toISOString(),
          })),
        ),
      deleteMessage: (conversationId, messageId) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.filter((message) => message.id !== messageId),
            updatedAt: new Date().toISOString(),
          })),
        ),
      setConversationMessages: (conversationId, messages) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            messages,
            visibleCount: Math.max(30, messages.length),
            updatedAt: new Date().toISOString(),
            title:
              conversation.title === "New Conversation"
                ? createConversationTitle(messages.find((entry) => entry.role === "user"))
                : conversation.title,
          })),
        ),
      increaseVisibleCount: (conversationId, amount) =>
        set((state) =>
          upsertConversation(state, conversationId, (conversation) => ({
            ...conversation,
            visibleCount: Math.min(conversation.messages.length, conversation.visibleCount + amount),
          })),
        ),
    }),
    {
      name: "voiceforge.chat",
      storage: createJSONStorage(() => window.localStorage),
      partialize: (state) => ({
        conversations: state.conversations,
        orderedConversationIds: state.orderedConversationIds,
        activeConversationId: state.activeConversationId,
        search: state.search,
      }),
    },
  ),
);
