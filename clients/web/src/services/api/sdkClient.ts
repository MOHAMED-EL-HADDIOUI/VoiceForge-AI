import {
  createVoiceForgeClient,
  type TokenSnapshot,
  type VoiceForgeClient,
} from "@voiceforge/sdk";

import { env } from "@/lib/env";
import { useAuthStore } from "@/store/auth-store";
import { usePreferencesStore } from "@/store/preferences-store";

interface CachedClient {
  key: string;
  client: VoiceForgeClient;
}

let cachedClient: CachedClient | null = null;

function normalizeOptional(value: string | null | undefined): string | undefined {
  if (typeof value !== "string") {
    return undefined;
  }
  const normalized = value.trim();
  return normalized.length > 0 ? normalized : undefined;
}

const authTokenStorage = {
  get(): TokenSnapshot | null {
    const session = useAuthStore.getState().session;
    if (!session) {
      return null;
    }
    return {
      accessToken: session.accessToken,
      tokenType: session.tokenType,
      expiresAt: session.expiresAt,
      refreshExpiresAt: session.refreshExpiresAt,
    };
  },
  set(tokens: TokenSnapshot): void {
    const authStore = useAuthStore.getState();
    const session = authStore.session;
    if (!session) {
      return;
    }
    authStore.setSession({
      ...session,
      accessToken: tokens.accessToken,
      tokenType: tokens.tokenType ?? session.tokenType,
      expiresAt: tokens.expiresAt ?? session.expiresAt,
      refreshExpiresAt: tokens.refreshExpiresAt ?? session.refreshExpiresAt,
    });
  },
  clear(): void {
    useAuthStore.getState().clearSession();
  },
};

function buildClientKey(apiKey: string | undefined, apiKeyId: string | undefined, orgId: string | undefined): string {
  return JSON.stringify({
    baseUrl: env.apiBaseUrl,
    apiKey: apiKey ?? "",
    apiKeyId: apiKeyId ?? "",
    orgId: orgId ?? "",
  });
}

export function getVoiceForgeSdkClient(): VoiceForgeClient {
  const apiKeyOverride = normalizeOptional(usePreferencesStore.getState().apiKeyOverride);
  const apiKey = apiKeyOverride ?? normalizeOptional(env.apiKey);
  const apiKeyId = normalizeOptional(env.apiKeyId);
  const orgId = normalizeOptional(env.orgId);
  const clientKey = buildClientKey(apiKey, apiKeyId, orgId);

  if (cachedClient && cachedClient.key === clientKey) {
    return cachedClient.client;
  }

  const client = createVoiceForgeClient({
    baseUrl: env.apiBaseUrl,
    apiKey,
    apiKeyId,
    orgId,
    tokenStorage: authTokenStorage,
  });
  cachedClient = {
    key: clientKey,
    client,
  };
  return client;
}
