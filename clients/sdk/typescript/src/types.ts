export type ModelSwitchingStrategy = "immediate" | "gradual" | "next_turn" | "ab_test";

export interface UserProfile {
  email: string;
}

export interface AuthSession {
  access_token: string;
  token_type: string;
  expires_at: string;
  refresh_expires_at: string;
  user: UserProfile;
}

export interface AuthLoginRequest {
  email: string;
  password: string;
}

export interface AuthRegisterRequest {
  email: string;
  password: string;
}

export interface AuthConfigResponse {
  enabled: boolean;
  updated_at: string;
}

export interface AuthLogoutResponse {
  ok: boolean;
}

export interface SelectedModels {
  conversation: string;
  asr: string;
  tts: string;
  switching_strategy: ModelSwitchingStrategy;
}

export interface ConversationTurnRequest {
  conversation_id?: string;
  message: string;
  request_id?: string;
  preferred_models?: Record<string, string>;
  switching_strategy?: ModelSwitchingStrategy;
  metadata?: Record<string, string>;
}

export interface ConversationTurnResponse {
  conversation_id: string;
  selected_models: SelectedModels;
  response_text: string;
  latency_ms: number;
  trace_id: string;
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  updated_at: string;
}

export interface ConversationListResponse {
  conversations: ConversationSummary[];
}

export interface ConversationTurn {
  role: "user" | "assistant" | "system";
  text: string;
  timestamp: string;
}

export interface ConversationSession {
  conversation_id: string;
  owner?: string;
  org_id?: string;
  active_models?: Record<string, string>;
  turns: ConversationTurn[];
  title?: string;
  updated_at?: string;
}

export interface ConversationDeleteResponse {
  ok: boolean;
  conversation_id: string;
}

export interface ApiKeySelector {
  api_key?: string;
  key_id?: string;
}

export interface KeyStateResponse {
  identifier: string;
  revoked?: boolean;
  expired?: boolean;
  expires_at?: string | null;
}

export interface ApiKeyCreateRequest {
  scopes?: string[];
  expires_at?: string | null;
  key_id?: string;
}

export interface ApiKeyCreateResponse {
  api_key: string;
  key_id?: string;
  scopes: string[];
  expires_at?: string | null;
}

export interface ApiKeyListItem {
  identifier: string;
  scopes: string[];
  revoked: boolean;
  expires_at?: string | null;
}

export interface ApiKeyListResponse {
  items: ApiKeyListItem[];
}

export interface VoiceEnrollmentCreateRequest {
  sample_b64: string;
  content_type?: string;
  sample_rate_hz?: number;
  metadata?: Record<string, unknown>;
}

export interface VoiceEnrollmentResponse {
  enrollment_id: string;
  user_id: string;
  content_type: string;
  sample_rate_hz?: number | null;
  sample_sha256: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface VoiceProfileCreateRequest {
  name: string;
  enrollment_ids?: string[];
  seed_sample_b64?: string;
  is_public?: boolean;
  metadata?: Record<string, unknown>;
}

export interface VoiceProfileResponse {
  profile_id: string;
  user_id: string;
  name: string;
  enrollment_ids: string[];
  is_public: boolean;
  metadata?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface TTSSynthesizeRequest {
  model?: string;
  input: string;
  voice?: string;
  format?: "wav" | "mp3";
  sample_rate?: number;
  speaker_embedding?: number[];
  reference_audio?: string;
}

export interface TranslationLanguagesResponse {
  languages: Record<string, string>;
  count: number;
}

export interface TranslationDetectRequest {
  text: string;
  conversation_id?: string;
}

export interface TranslationDetectResponse {
  language: string;
  confidence: number;
  latency_ms: number;
  conversation_id: string;
}

export interface TranslationTranslateRequest {
  text: string;
  source_lang: string;
  target_lang: string;
  preserve_formatting?: boolean;
  conversation_id?: string;
}

export interface TranslationTranslateResponse {
  translated_text: string;
  source_lang: string;
  target_lang: string;
  cached: boolean;
  fallback: boolean;
  latency_ms: number;
  conversation_id: string;
}

export interface VoiceCloneCreateRequest {
  voice_id?: string;
  display_name: string;
  audio_base64: string;
  language?: string;
  metadata?: Record<string, unknown>;
  conversation_id?: string;
}

export interface VoiceCloneCreateResponse {
  voice_id: string;
  display_name: string;
  language: string;
  model_id: string;
  embedding_dim: number;
  created_at: string;
  fallback: boolean;
  latency_ms: number;
}

export interface ClonedVoice {
  voice_id: string;
  owner?: string;
  display_name: string;
  language: string;
  created_at: string;
  metadata?: Record<string, unknown>;
  embedding_dim?: number;
}

export interface VoiceCloneListResponse {
  count: number;
  items: ClonedVoice[];
}

export interface VoiceCloneDeleteResponse {
  ok: boolean;
  voice_id: string;
}

export interface VoiceCloneSynthesizeRequest {
  text: string;
  speed?: number;
  pitch?: number;
  conversation_id?: string;
}

export interface VoiceCloneSynthesizeResponse {
  voice_id: string;
  audio_b64: string;
  audio_format: string;
  latency_ms: number;
  conversation_id: string;
}

export interface OrganizationCreateRequest {
  name: string;
}

export interface OrganizationInviteRequest {
  email: string;
  role?: string;
}

export interface OrganizationMembersResponse {
  count: number;
  items: Array<{
    user_email: string;
    role: string;
    joined_at?: string;
  }>;
}

export interface OrganizationResponse {
  org_id: string;
  name: string;
  created_by: string;
  created_at: string;
}

export interface OrganizationUsagePeriod {
  name: "day" | "week" | "month" | "custom";
  window_days: number;
  start: string;
  end: string;
}

export interface OrganizationUsageQueryOptions {
  period?: "day" | "week" | "month";
  start?: string;
  end?: string;
}

export interface OrganizationUsageTotals {
  calls_period: number;
  tokens_in_period: number;
  tokens_out_period: number;
  tokens_period: number;
  cost_usd_period: number;
  conversations_period: number;
  calls_today: number;
  tokens_today: number;
  conversations_total: number;
}

export interface OrganizationUsageMember {
  role: string;
  calls_period: number;
  tokens_in_period: number;
  tokens_out_period: number;
  tokens_period: number;
  cost_usd_period: number;
  conversations_period: number;
  calls_today: number;
  tokens_today: number;
  conversations_total: number;
  last_activity_at: string | null;
}

export interface OrganizationUsageResponse {
  org_id: string;
  generated_at: string;
  period: OrganizationUsagePeriod;
  totals: OrganizationUsageTotals;
  members: Record<string, OrganizationUsageMember>;
}

export interface StreamRequest {
  message: string;
  request_id?: string;
  preferred_models?: Record<string, string>;
  switching_strategy?: ModelSwitchingStrategy;
}

export interface StreamStartEvent {
  event: "start";
  conversation_id: string;
  request_id?: string;
  replayed?: boolean;
  selected_models?: Record<string, string>;
}

export interface StreamChunkEvent {
  event: "chunk";
  token: string;
  request_id?: string;
  index?: number;
}

export interface StreamEndEvent {
  event: "end";
  conversation_id: string;
  request_id?: string;
  replayed?: boolean;
}

export interface StreamErrorEvent {
  event: "error";
  detail: string;
  request_id?: string;
}

export type StreamEvent = StreamStartEvent | StreamChunkEvent | StreamEndEvent | StreamErrorEvent;

export interface StreamConversationOptions {
  conversationId: string;
  message: string;
  requestId?: string;
  preferredModels?: Record<string, string>;
  switchingStrategy?: ModelSwitchingStrategy;
  maxReconnectAttempts?: number;
  reconnectBaseDelayMs?: number;
  onEvent: (event: StreamEvent) => void;
  onError?: (error: Error) => void;
  onClose?: () => void;
}

export interface TokenSnapshot {
  accessToken: string;
  tokenType?: string;
  expiresAt?: string;
  refreshExpiresAt?: string;
}

export interface VoiceForgeClientOptions {
  baseUrl: string;
  apiKey?: string;
  apiKeyId?: string;
  orgId?: string;
  timeoutMs?: number;
  maxRetries?: number;
  retryBaseDelayMs?: number;
  fetch?: typeof fetch;
  tokenStorage?: TokenStorage;
}

export interface TokenStorage {
  get(): TokenSnapshot | null;
  set(tokens: TokenSnapshot): void;
  clear(): void;
}
