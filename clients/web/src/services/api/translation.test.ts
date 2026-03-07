import { VoiceForgeError } from "@voiceforge/sdk";
import toast from "react-hot-toast";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { translationAPI } from "@/services/api/translation";
import { getVoiceForgeSdkClient } from "@/services/api/sdkClient";

vi.mock("react-hot-toast", () => ({
  default: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

vi.mock("@/services/api/sdkClient", () => ({
  getVoiceForgeSdkClient: vi.fn(),
}));

describe("translationAPI", () => {
  const sdkClient = {
    listTranslationLanguages: vi.fn(),
    detectLanguage: vi.fn(),
    translateText: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getVoiceForgeSdkClient).mockReturnValue(
      sdkClient as unknown as ReturnType<typeof getVoiceForgeSdkClient>,
    );
  });

  it("loads languages through the SDK client", async () => {
    sdkClient.listTranslationLanguages.mockResolvedValue({
      languages: { en: "English", fr: "French" },
      count: 2,
    });

    const languages = await translationAPI.getSupportedLanguages();

    expect(languages).toEqual({ en: "English", fr: "French" });
    expect(sdkClient.listTranslationLanguages).toHaveBeenCalledTimes(1);
  });

  it("translates text through SDK orchestration", async () => {
    sdkClient.translateText.mockResolvedValue({
      translated_text: "Hello",
      source_lang: "fr",
      target_lang: "en",
      cached: false,
      fallback: false,
      latency_ms: 7,
      conversation_id: "conv-translate-1",
    });

    const response = await translationAPI.translate({
      text: "Bonjour",
      source_lang: "fr",
      target_lang: "en",
      preserve_formatting: true,
    });

    expect(response.translated_text).toBe("Hello");
    expect(sdkClient.translateText).toHaveBeenCalledWith({
      text: "Bonjour",
      source_lang: "fr",
      target_lang: "en",
      preserve_formatting: true,
    });
  });

  it("detects language through SDK orchestration", async () => {
    sdkClient.detectLanguage.mockResolvedValue({
      language: "fr",
      confidence: 0.99,
      alternatives: [
        { language: "fr", confidence: 0.99 },
        { language: "es", confidence: 0.01 },
      ],
    });

    const response = await translationAPI.detectLanguage({
      text: "Bonjour le monde",
    });

    expect(response.language).toBe("fr");
    expect(sdkClient.detectLanguage).toHaveBeenCalledWith({
      text: "Bonjour le monde",
    });
  });

  it("rethrows and shows error when detectLanguage fails", async () => {
    sdkClient.detectLanguage.mockRejectedValue(new Error("detect timeout"));

    await expect(translationAPI.detectLanguage({ text: "Bonjour" })).rejects.toThrow("detect timeout");
    expect(toast.error).toHaveBeenCalledWith("detect timeout");
  });

  it("rethrows and shows error when language listing fails", async () => {
    sdkClient.listTranslationLanguages.mockRejectedValue(new Error("languages timeout"));

    await expect(translationAPI.getSupportedLanguages()).rejects.toThrow("languages timeout");
    expect(toast.error).toHaveBeenCalledWith("languages timeout");
  });

  it("returns true from healthCheck when language listing succeeds", async () => {
    sdkClient.listTranslationLanguages.mockResolvedValue({
      languages: { en: "English" },
      count: 1,
    });

    await expect(translationAPI.healthCheck()).resolves.toBe(true);
  });

  it("returns false from healthCheck when language listing fails", async () => {
    sdkClient.listTranslationLanguages.mockRejectedValue(new Error("translation down"));

    await expect(translationAPI.healthCheck()).resolves.toBe(false);
  });

  it("shows invalid request toast for sdk 400 errors", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("text is required", { status: 400, code: "bad_request" }),
    );

    await expect(
      translationAPI.translate({
        text: "",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Invalid request: text is required");
  });

  it("shows billing toast for sdk 402 errors", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("inactive billing", { status: 402, code: "billing_required" }),
    );

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Billing account is not active");
  });

  it("shows access toast for sdk 403 errors", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("forbidden", { status: 403, code: "forbidden" }),
    );

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Access denied for translation");
  });

  it("shows disabled-feature toast for sdk 404 errors", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("disabled", { status: 404, code: "not_found" }),
    );

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Translation feature is disabled");
  });

  it("shows validation toast for sdk 422 errors", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("unsupported language pair", { status: 422, code: "validation_error" }),
    );

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "xx",
        target_lang: "yy",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Validation error: unsupported language pair");
  });

  it("shows generic sdk message for unexpected status", async () => {
    sdkClient.translateText.mockRejectedValue(
      new VoiceForgeError("translation unavailable", { status: 503, code: "unavailable" }),
    );

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("translation unavailable");
  });

  it("shows standard error message for generic Error", async () => {
    sdkClient.translateText.mockRejectedValue(new Error("request timeout"));

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBeInstanceOf(Error);

    expect(toast.error).toHaveBeenCalledWith("request timeout");
  });

  it("shows network fallback for unknown errors", async () => {
    sdkClient.translateText.mockRejectedValue("socket hangup");

    await expect(
      translationAPI.translate({
        text: "Hello",
        source_lang: "en",
        target_lang: "fr",
      }),
    ).rejects.toBe("socket hangup");

    expect(toast.error).toHaveBeenCalledWith("Network error. Please check your connection.");
  });
});
