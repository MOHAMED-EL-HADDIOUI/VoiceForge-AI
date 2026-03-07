import {
  createVoiceForgeClient,
  type ClonedVoice,
  type StreamConversationOptions,
  type TranslationDetectRequest,
  type TranslationDetectResponse,
  type TranslationLanguagesResponse,
  type TranslationTranslateRequest,
  type TranslationTranslateResponse,
  type VoiceCloneCreateRequest,
  type VoiceCloneCreateResponse,
  type VoiceCloneDeleteResponse,
  type VoiceCloneListResponse,
  type VoiceCloneSynthesizeRequest,
  type VoiceCloneSynthesizeResponse,
  type VoiceForgeClient,
  type OrganizationUsageQueryOptions,
  type OrganizationUsageResponse,
} from "@voiceforge/sdk";

import { apiBaseUrl, apiKey, apiKeyId, orgId } from "../config";


let cachedClient: VoiceForgeClient | null = null;

export function getVoiceForgeClient(): VoiceForgeClient {
  if (cachedClient) {
    return cachedClient;
  }
  cachedClient = createVoiceForgeClient({
    baseUrl: apiBaseUrl,
    apiKey,
    apiKeyId,
    orgId,
  });
  return cachedClient;
}

export function startConversationStream(options: StreamConversationOptions): () => void {
  return getVoiceForgeClient().streamConversation(options);
}

export async function listTranslationLanguages(): Promise<TranslationLanguagesResponse> {
  return getVoiceForgeClient().listTranslationLanguages();
}

export async function detectLanguage(
  payload: TranslationDetectRequest,
): Promise<TranslationDetectResponse> {
  return getVoiceForgeClient().detectLanguage(payload);
}

export async function translateText(
  payload: TranslationTranslateRequest,
): Promise<TranslationTranslateResponse> {
  return getVoiceForgeClient().translateText(payload);
}

export async function cloneVoice(payload: VoiceCloneCreateRequest): Promise<VoiceCloneCreateResponse> {
  return getVoiceForgeClient().cloneVoice(payload);
}

export async function listClonedVoices(): Promise<VoiceCloneListResponse> {
  return getVoiceForgeClient().listClonedVoices();
}

export async function getClonedVoice(voiceId: string): Promise<ClonedVoice> {
  return getVoiceForgeClient().getClonedVoice(voiceId);
}

export async function deleteClonedVoice(voiceId: string): Promise<VoiceCloneDeleteResponse> {
  return getVoiceForgeClient().deleteClonedVoice(voiceId);
}

export async function synthesizeWithClonedVoice(
  voiceId: string,
  payload: VoiceCloneSynthesizeRequest,
): Promise<VoiceCloneSynthesizeResponse> {
  return getVoiceForgeClient().synthesizeWithClonedVoice(voiceId, payload);
}

export async function getOrganizationUsage(
  orgId: string,
  options: OrganizationUsageQueryOptions = {},
): Promise<OrganizationUsageResponse> {
  return getVoiceForgeClient().getOrganizationUsage(orgId, options);
}
