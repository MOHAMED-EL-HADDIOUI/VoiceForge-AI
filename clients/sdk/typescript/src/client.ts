import { VoiceForgeError } from "./errors";
import { createDefaultTokenStorage } from "./token-store";
import type {
  ApiKeyCreateRequest,
  ApiKeyCreateResponse,
  ApiKeyListResponse,
  ApiKeySelector,
  AuthConfigResponse,
  AuthLoginRequest,
  AuthLogoutResponse,
  AuthRegisterRequest,
  AuthSession,
  ClonedVoice,
  ConversationDeleteResponse,
  ConversationListResponse,
  ConversationSession,
  ConversationTurnRequest,
  ConversationTurnResponse,
  KeyStateResponse,
  OrganizationCreateRequest,
  OrganizationInviteRequest,
  OrganizationMembersResponse,
  OrganizationUsageQueryOptions,
  OrganizationResponse,
  OrganizationUsageResponse,
  StreamConversationOptions,
  StreamEvent,
  StreamRequest,
  TokenSnapshot,
  TranslationDetectRequest,
  TranslationDetectResponse,
  TranslationLanguagesResponse,
  TranslationTranslateRequest,
  TranslationTranslateResponse,
  TTSSynthesizeRequest,
  UserProfile,
  VoiceCloneCreateRequest,
  VoiceCloneCreateResponse,
  VoiceCloneDeleteResponse,
  VoiceCloneListResponse,
  VoiceCloneSynthesizeRequest,
  VoiceCloneSynthesizeResponse,
  VoiceEnrollmentCreateRequest,
  VoiceEnrollmentResponse,
  VoiceForgeClientOptions,
  VoiceProfileCreateRequest,
  VoiceProfileResponse,
} from "./types";

const DEFAULT_TIMEOUT_MS = 20_000;
const DEFAULT_MAX_RETRIES = 3;
const DEFAULT_RETRY_BASE_DELAY_MS = 250;

interface RequestOptions {
  skipAuth?: boolean;
  skipRefresh?: boolean;
  retries?: number;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function toWebSocketBaseUrl(httpBaseUrl: string): string {
  const trimmed = httpBaseUrl.replace(/\/+$/, "");
  if (trimmed.startsWith("https://")) {
    return trimmed.replace("https://", "wss://");
  }
  if (trimmed.startsWith("http://")) {
    return trimmed.replace("http://", "ws://");
  }
  return trimmed;
}

function extractErrorDetail(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const record = payload as Record<string, unknown>;
  const detail = record.detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const joined = detail.map((entry) => String(entry)).join("; ").trim();
    return joined || null;
  }
  return null;
}

function parseStreamEvent(value: unknown): StreamEvent | null {
  if (!value || typeof value !== "object") {
    return null;
  }
  const candidate = value as Record<string, unknown>;
  const event = candidate.event;
  if (event === "start" && typeof candidate.conversation_id === "string") {
    return candidate as unknown as StreamEvent;
  }
  if (event === "chunk" && typeof candidate.token === "string") {
    return candidate as unknown as StreamEvent;
  }
  if (event === "end" && typeof candidate.conversation_id === "string") {
    return candidate as unknown as StreamEvent;
  }
  if (event === "error" && typeof candidate.detail === "string") {
    return candidate as unknown as StreamEvent;
  }
  return null;
}

function normalizeRequestId(rawRequestId: string | undefined): string | undefined {
  if (typeof rawRequestId !== "string") {
    return undefined;
  }
  const normalized = rawRequestId.trim();
  return normalized.length > 0 ? normalized : undefined;
}

export class VoiceForgeClient {
  private readonly baseUrl: string;
  private readonly apiKey?: string;
  private readonly apiKeyId?: string;
  private readonly orgId?: string;
  private readonly timeoutMs: number;
  private readonly maxRetries: number;
  private readonly retryBaseDelayMs: number;
  private readonly fetchImpl: typeof fetch;
  private readonly tokenStorage: VoiceForgeClientOptions["tokenStorage"];
  private refreshPromise: Promise<AuthSession> | null = null;

  constructor(options: VoiceForgeClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, "");
    this.apiKey = options.apiKey;
    this.apiKeyId = options.apiKeyId;
    this.orgId = typeof options.orgId === "string" ? options.orgId.trim() || undefined : undefined;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.maxRetries = options.maxRetries ?? DEFAULT_MAX_RETRIES;
    this.retryBaseDelayMs = options.retryBaseDelayMs ?? DEFAULT_RETRY_BASE_DELAY_MS;

    const fetchCandidate = options.fetch ?? globalThis.fetch;
    if (!fetchCandidate) {
      throw new VoiceForgeError("No fetch implementation available", {
        code: "missing_fetch",
      });
    }
    this.fetchImpl = fetchCandidate;
    this.tokenStorage = options.tokenStorage ?? createDefaultTokenStorage();
  }

  getTokenSnapshot(): TokenSnapshot | null {
    return this.tokenStorage?.get() ?? null;
  }

  setTokenSnapshot(tokens: TokenSnapshot): void {
    this.tokenStorage?.set(tokens);
  }

  clearTokenSnapshot(): void {
    this.tokenStorage?.clear();
  }

  async getAuthConfig(): Promise<AuthConfigResponse> {
    return this.requestJson<AuthConfigResponse>("GET", "/v1/auth/config", undefined, {
      skipAuth: true,
      skipRefresh: true,
    });
  }

  async login(payload: AuthLoginRequest): Promise<AuthSession> {
    const session = await this.requestJson<AuthSession>("POST", "/v1/auth/login", payload, {
      skipAuth: true,
      skipRefresh: true,
      retries: 1,
    });
    this.persistSession(session);
    return session;
  }

  async register(payload: AuthRegisterRequest): Promise<AuthSession> {
    const session = await this.requestJson<AuthSession>("POST", "/v1/auth/register", payload, {
      skipAuth: true,
      skipRefresh: true,
      retries: 1,
    });
    this.persistSession(session);
    return session;
  }

  async refresh(): Promise<AuthSession> {
    if (this.refreshPromise) {
      return this.refreshPromise;
    }

    this.refreshPromise = this.requestJson<AuthSession>("POST", "/v1/auth/refresh", undefined, {
      skipAuth: true,
      skipRefresh: true,
      retries: 1,
    })
      .then((session) => {
        this.persistSession(session);
        return session;
      })
      .finally(() => {
        this.refreshPromise = null;
      });

    return this.refreshPromise;
  }

  async logout(): Promise<AuthLogoutResponse> {
    try {
      const response = await this.requestJson<AuthLogoutResponse>("POST", "/v1/auth/logout", undefined, {
        skipRefresh: true,
        retries: 1,
      });
      return response;
    } finally {
      this.clearTokenSnapshot();
    }
  }

  async getMe(): Promise<UserProfile> {
    return this.requestJson<UserProfile>("GET", "/v1/auth/me");
  }

  async createConversation(input: Omit<ConversationTurnRequest, "conversation_id">): Promise<ConversationTurnResponse> {
    return this.sendMessage({ ...input, conversation_id: undefined });
  }

  async sendMessage(payload: ConversationTurnRequest): Promise<ConversationTurnResponse> {
    const requestId = normalizeRequestId(payload.request_id);
    const normalizedPayload: ConversationTurnRequest = {
      ...payload,
      request_id: requestId,
    };
    if (!requestId) {
      delete normalizedPayload.request_id;
    }
    return this.requestJson<ConversationTurnResponse>("POST", "/v1/conversations/turn", normalizedPayload);
  }

  async sendConversationTurn(payload: ConversationTurnRequest): Promise<ConversationTurnResponse> {
    return this.sendMessage(payload);
  }

  async listConversations(limit = 20): Promise<ConversationListResponse> {
    return this.requestJson<ConversationListResponse>("GET", `/v1/conversations?limit=${Math.max(1, Math.min(limit, 100))}`);
  }

  async getConversation(conversationId: string): Promise<ConversationSession> {
    return this.requestJson<ConversationSession>("GET", `/v1/conversations/${encodeURIComponent(conversationId)}`);
  }

  async deleteConversation(conversationId: string): Promise<ConversationDeleteResponse> {
    return this.requestJson<ConversationDeleteResponse>("DELETE", `/v1/conversations/${encodeURIComponent(conversationId)}`);
  }

  connectWebSocket(options: StreamConversationOptions): () => void {
    return this.streamConversation(options);
  }

  streamConversation(options: StreamConversationOptions): () => void {
    if (typeof WebSocket === "undefined") {
      throw new VoiceForgeError("WebSocket is not available in this runtime", {
        code: "missing_websocket",
      });
    }

    const maxReconnectAttempts = options.maxReconnectAttempts ?? 3;
    const reconnectBaseDelayMs = options.reconnectBaseDelayMs ?? 500;
    const requestId = options.requestId ?? crypto.randomUUID();

    let closedByUser = false;
    let reconnectAttempts = 0;
    let socket: WebSocket | null = null;

    const open = () => {
      const wsBaseUrl = toWebSocketBaseUrl(this.baseUrl);
      const url = new URL(`${wsBaseUrl}/v1/stream/${encodeURIComponent(options.conversationId)}`);

      const tokens = this.getTokenSnapshot();
      if (tokens?.accessToken) {
        url.searchParams.set("access_token", tokens.accessToken);
      }
      if (this.apiKey) {
        url.searchParams.set("api_key", this.apiKey);
      }
      if (this.apiKeyId) {
        url.searchParams.set("api_key_id", this.apiKeyId);
      }

      socket = new WebSocket(url.toString());
      socket.onopen = () => {
        reconnectAttempts = 0;
        const payload: StreamRequest = {
          message: options.message,
          request_id: requestId,
          preferred_models: options.preferredModels,
          switching_strategy: options.switchingStrategy,
        };
        socket?.send(JSON.stringify(payload));
      };

      socket.onmessage = (event) => {
        try {
          const parsed = parseStreamEvent(JSON.parse(String(event.data)));
          if (!parsed) {
            options.onError?.(new Error("Invalid stream payload"));
            return;
          }
          options.onEvent(parsed);
        } catch (error) {
          options.onError?.(error instanceof Error ? error : new Error("Failed to parse stream payload"));
        }
      };

      socket.onerror = () => {
        options.onError?.(new Error("WebSocket error"));
      };

      socket.onclose = () => {
        if (closedByUser) {
          options.onClose?.();
          return;
        }

        if (reconnectAttempts >= maxReconnectAttempts) {
          options.onClose?.();
          return;
        }

        reconnectAttempts += 1;
        const delayMs = reconnectBaseDelayMs * 2 ** (reconnectAttempts - 1);
        setTimeout(open, delayMs);
      };
    };

    open();

    return () => {
      closedByUser = true;
      if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
        socket.close();
      }
      options.onClose?.();
    };
  }

  async createApiKey(payload: ApiKeyCreateRequest): Promise<ApiKeyCreateResponse> {
    return this.requestJson<ApiKeyCreateResponse>("POST", "/v1/admin/keys/create", payload);
  }

  async revokeApiKey(payload: ApiKeySelector): Promise<KeyStateResponse> {
    return this.requestJson<KeyStateResponse>("POST", "/v1/admin/keys/revoke", payload);
  }

  async listApiKeys(): Promise<ApiKeyListResponse> {
    return this.requestJson<ApiKeyListResponse>("GET", "/v1/admin/keys");
  }

  async uploadEnrollment(payload: VoiceEnrollmentCreateRequest): Promise<VoiceEnrollmentResponse> {
    return this.requestJson<VoiceEnrollmentResponse>("POST", "/v1/voice/enrollment", payload);
  }

  async createVoiceProfile(payload: VoiceProfileCreateRequest): Promise<VoiceProfileResponse> {
    return this.requestJson<VoiceProfileResponse>("POST", "/v1/voice/profiles", payload);
  }

  async synthesize(payload: TTSSynthesizeRequest): Promise<ArrayBuffer> {
    const response = await this.requestRaw("POST", "/model/tts/v1/audio/speech", payload);
    return response.arrayBuffer();
  }

  async listTranslationLanguages(): Promise<TranslationLanguagesResponse> {
    return this.requestJson<TranslationLanguagesResponse>("GET", "/v1/translation/languages");
  }

  async detectLanguage(payload: TranslationDetectRequest): Promise<TranslationDetectResponse> {
    return this.requestJson<TranslationDetectResponse>("POST", "/v1/translation/detect", payload);
  }

  async translateText(payload: TranslationTranslateRequest): Promise<TranslationTranslateResponse> {
    return this.requestJson<TranslationTranslateResponse>("POST", "/v1/translation/translate", payload);
  }

  async cloneVoice(payload: VoiceCloneCreateRequest): Promise<VoiceCloneCreateResponse> {
    return this.requestJson<VoiceCloneCreateResponse>("POST", "/v1/voice-cloning/voices/clone", payload);
  }

  async listClonedVoices(): Promise<VoiceCloneListResponse> {
    return this.requestJson<VoiceCloneListResponse>("GET", "/v1/voice-cloning/voices");
  }

  async getClonedVoice(voiceId: string): Promise<ClonedVoice> {
    return this.requestJson<ClonedVoice>("GET", `/v1/voice-cloning/voices/${encodeURIComponent(voiceId)}`);
  }

  async deleteClonedVoice(voiceId: string): Promise<VoiceCloneDeleteResponse> {
    return this.requestJson<VoiceCloneDeleteResponse>(
      "DELETE",
      `/v1/voice-cloning/voices/${encodeURIComponent(voiceId)}`,
    );
  }

  async synthesizeWithClonedVoice(
    voiceId: string,
    payload: VoiceCloneSynthesizeRequest,
  ): Promise<VoiceCloneSynthesizeResponse> {
    return this.requestJson<VoiceCloneSynthesizeResponse>(
      "POST",
      `/v1/voice-cloning/voices/${encodeURIComponent(voiceId)}/synthesize`,
      payload,
    );
  }

  async createOrganization(payload: OrganizationCreateRequest): Promise<OrganizationResponse> {
    return this.requestJson<OrganizationResponse>("POST", "/v1/organizations", payload);
  }

  async inviteToOrganization(orgId: string, payload: OrganizationInviteRequest): Promise<Record<string, unknown>> {
    return this.requestJson<Record<string, unknown>>(
      "POST",
      `/v1/organizations/${encodeURIComponent(orgId)}/invitations`,
      payload,
    );
  }

  async listOrganizationMembers(orgId: string): Promise<OrganizationMembersResponse> {
    return this.requestJson<OrganizationMembersResponse>(
      "GET",
      `/v1/organizations/${encodeURIComponent(orgId)}/members`,
    );
  }

  async getOrganizationUsage(
    orgId: string,
    options: OrganizationUsageQueryOptions = {},
  ): Promise<OrganizationUsageResponse> {
    const period = options.period ?? "day";
    if (!["day", "week", "month"].includes(period)) {
      throw new VoiceForgeError("period must be one of: day, week, month", {
        code: "invalid_usage_period",
      });
    }

    const params = new URLSearchParams();
    params.set("period", period);

    const startRaw = options.start?.trim() ?? "";
    const endRaw = options.end?.trim() ?? "";
    if (startRaw || endRaw) {
      if (!startRaw || !endRaw) {
        throw new VoiceForgeError("start and end must be provided together", {
          code: "invalid_usage_range",
        });
      }
      const datePattern = /^\d{4}-\d{2}-\d{2}$/;
      if (!datePattern.test(startRaw) || !datePattern.test(endRaw)) {
        throw new VoiceForgeError("start and end must use YYYY-MM-DD format", {
          code: "invalid_usage_range",
        });
      }
      if (endRaw < startRaw) {
        throw new VoiceForgeError("end must be on or after start", {
          code: "invalid_usage_range",
        });
      }
      params.set("start", startRaw);
      params.set("end", endRaw);
    }

    return this.requestJson<OrganizationUsageResponse>(
      "GET",
      `/v1/organizations/${encodeURIComponent(orgId)}/usage?${params.toString()}`,
    );
  }

  private persistSession(session: AuthSession): void {
    this.setTokenSnapshot({
      accessToken: session.access_token,
      tokenType: session.token_type,
      expiresAt: session.expires_at,
      refreshExpiresAt: session.refresh_expires_at,
    });
  }

  private buildHeaders(options: RequestOptions): Headers {
    const headers = new Headers();
    headers.set("Content-Type", "application/json");

    if (this.apiKey) {
      headers.set("x-api-key", this.apiKey);
    }
    if (this.apiKeyId) {
      headers.set("x-api-key-id", this.apiKeyId);
    }
    if (this.orgId) {
      headers.set("x-org-id", this.orgId);
    }

    if (!options.skipAuth) {
      const token = this.getTokenSnapshot()?.accessToken;
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
    }

    return headers;
  }

  private async requestJson<T>(
    method: string,
    path: string,
    body?: unknown,
    options: RequestOptions = {},
  ): Promise<T> {
    const response = await this.requestRaw(method, path, body, options);
    if (response.status === 204) {
      return {} as T;
    }
    return (await response.json()) as T;
  }

  private async requestRaw(
    method: string,
    path: string,
    body?: unknown,
    options: RequestOptions = {},
  ): Promise<Response> {
    const retries = options.retries ?? this.maxRetries;
    const url = path.startsWith("http://") || path.startsWith("https://") ? path : `${this.baseUrl}${path}`;

    const execute = async (): Promise<Response> => {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), this.timeoutMs);
      try {
        const response = await this.fetchImpl(url, {
          method,
          headers: this.buildHeaders(options),
          body: body === undefined ? undefined : JSON.stringify(body),
          credentials: "include",
          signal: controller.signal,
        });

        if (response.status === 401 && !options.skipRefresh && !options.skipAuth) {
          try {
            await this.refresh();
          } catch {
            this.clearTokenSnapshot();
            throw new VoiceForgeError("Authentication required", {
              status: 401,
              code: "unauthorized",
            });
          }

          return this.requestRaw(method, path, body, {
            ...options,
            skipRefresh: true,
            retries: 0,
          });
        }

        if (response.ok) {
          return response;
        }

        const isRetriableStatus = response.status === 429 || response.status >= 500;
        if (isRetriableStatus) {
          throw new VoiceForgeError(`Request failed with status ${response.status}`, {
            status: response.status,
            code: "retryable_http_error",
            details: response,
          });
        }

        let payload: unknown = null;
        try {
          payload = await response.json();
        } catch {
          payload = null;
        }
        const detail = extractErrorDetail(payload) ?? `Request failed with status ${response.status}`;
        throw new VoiceForgeError(detail, {
          status: response.status,
          code: "http_error",
          details: payload,
        });
      } finally {
        clearTimeout(timeout);
      }
    };

    let attempt = 0;
    while (true) {
      try {
        return await execute();
      } catch (error) {
        const retriable =
          error instanceof VoiceForgeError
            ? error.code === "retryable_http_error"
            : error instanceof Error;

        if (!retriable || attempt >= retries) {
          if (error instanceof VoiceForgeError) {
            throw error;
          }
          throw new VoiceForgeError(error instanceof Error ? error.message : "Request failed", {
            code: "request_failed",
            details: error,
          });
        }

        const delayMs = this.retryBaseDelayMs * 2 ** attempt;
        attempt += 1;
        await sleep(delayMs);
      }
    }
  }
}

export function createVoiceForgeClient(options: VoiceForgeClientOptions): VoiceForgeClient {
  return new VoiceForgeClient(options);
}
