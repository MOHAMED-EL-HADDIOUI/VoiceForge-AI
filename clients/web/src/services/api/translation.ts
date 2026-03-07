import {
  VoiceForgeError,
  type TranslationDetectRequest,
  type TranslationDetectResponse,
  type TranslationLanguagesResponse,
  type TranslationTranslateRequest,
  type TranslationTranslateResponse,
} from "@voiceforge/sdk";
import toast from "react-hot-toast";

import { getVoiceForgeSdkClient } from "@/services/api/sdkClient";

export type TranslateRequest = TranslationTranslateRequest;
export type TranslateResponse = TranslationTranslateResponse;
export type DetectLanguageRequest = TranslationDetectRequest;
export type DetectLanguageResponse = TranslationDetectResponse;
export type SupportedLanguages = Record<string, string>;

class TranslationAPI {
  private static showError(error: unknown): void {
    if (error instanceof VoiceForgeError) {
      const message = error.message || "Translation request failed";
      switch (error.status) {
        case 400:
          toast.error(`Invalid request: ${message}`);
          return;
        case 402:
          toast.error("Billing account is not active");
          return;
        case 403:
          toast.error("Access denied for translation");
          return;
        case 404:
          toast.error("Translation feature is disabled");
          return;
        case 422:
          toast.error(`Validation error: ${message}`);
          return;
        default:
          toast.error(message);
          return;
      }
    }

    if (error instanceof Error) {
      toast.error(error.message);
      return;
    }

    toast.error("Network error. Please check your connection.");
  }

  async translate(request: TranslateRequest): Promise<TranslateResponse> {
    try {
      return await getVoiceForgeSdkClient().translateText(request);
    } catch (error) {
      TranslationAPI.showError(error);
      throw error;
    }
  }

  async detectLanguage(request: DetectLanguageRequest): Promise<DetectLanguageResponse> {
    try {
      return await getVoiceForgeSdkClient().detectLanguage(request);
    } catch (error) {
      TranslationAPI.showError(error);
      throw error;
    }
  }

  async getSupportedLanguages(): Promise<SupportedLanguages> {
    try {
      const payload: TranslationLanguagesResponse = await getVoiceForgeSdkClient().listTranslationLanguages();
      return payload.languages;
    } catch (error) {
      TranslationAPI.showError(error);
      throw error;
    }
  }

  async healthCheck(): Promise<boolean> {
    try {
      await getVoiceForgeSdkClient().listTranslationLanguages();
      return true;
    } catch {
      return false;
    }
  }
}

export const translationAPI = new TranslationAPI();
