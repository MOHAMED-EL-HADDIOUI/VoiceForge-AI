export type Role = "system" | "user" | "assistant";

export interface Message {
  id: string;
  role: Role;
  content: string;
  createdAt: string;
  streaming?: boolean;
  error?: string;
  audioBlobKey?: string;
  modelId?: string;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: Message[];
  visibleCount: number;
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  updated_at: string;
}

export interface ConversationTurnRequest {
  conversation_id?: string;
  message: string;
  preferred_models?: Record<string, string>;
  switching_strategy?: "gradual" | "immediate" | "next_turn" | "ab_test";
}

export interface ConversationTurnResponse {
  conversation_id: string;
  response_text: string;
  latency_ms: number;
  trace_id: string;
}

export interface StreamEventStart {
  event: "start";
  conversation_id: string;
  request_id?: string;
  replayed?: boolean;
  selected_models?: Record<string, string>;
}

export interface StreamEventChunk {
  event: "chunk";
  token: string;
  request_id?: string;
}

export interface StreamEventEnd {
  event: "end";
  conversation_id: string;
  request_id?: string;
  replayed?: boolean;
}

export interface StreamEventError {
  event: "error";
  detail: string;
  request_id?: string;
}

export interface StreamEventAudio {
  event: "audio";
  chunk: string;
  request_id?: string;
}

export type StreamEvent = StreamEventStart | StreamEventChunk | StreamEventEnd | StreamEventError | StreamEventAudio;
