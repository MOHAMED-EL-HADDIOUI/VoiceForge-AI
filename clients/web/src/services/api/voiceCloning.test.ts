import { VoiceForgeError } from "@voiceforge/sdk";
import toast from "react-hot-toast";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { voiceCloningAPI } from "@/services/api/voiceCloning";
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

describe("voiceCloningAPI", () => {
  const sdkClient = {
    cloneVoice: vi.fn(),
    listClonedVoices: vi.fn(),
    getClonedVoice: vi.fn(),
    deleteClonedVoice: vi.fn(),
    synthesizeWithClonedVoice: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getVoiceForgeSdkClient).mockReturnValue(
      sdkClient as unknown as ReturnType<typeof getVoiceForgeSdkClient>,
    );
  });

  it("maps clone response into a cloned voice item", async () => {
    sdkClient.cloneVoice.mockResolvedValue({
      voice_id: "voice-sdk-1",
      display_name: "SDK Voice",
      language: "en",
      model_id: "cloned-1234",
      embedding_dim: 512,
      created_at: "2026-01-01T00:00:00Z",
      fallback: false,
      latency_ms: 12,
    });

    const response = await voiceCloningAPI.cloneVoice({
      display_name: "SDK Voice",
      audio_base64: "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=",
      language: "en",
      owner: "ignored-owner",
    });

    expect(response.voice_id).toBe("voice-sdk-1");
    expect(response.display_name).toBe("SDK Voice");
    expect(response.owner).toBe("");
    expect(sdkClient.cloneVoice).toHaveBeenCalledWith({
      display_name: "SDK Voice",
      audio_base64: "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=",
      language: "en",
    });
  });

  it("decodes synthesized base64 payload into a wav blob", async () => {
    sdkClient.synthesizeWithClonedVoice.mockResolvedValue({
      voice_id: "voice-sdk-1",
      audio_b64: "AQID",
      audio_format: "wav",
      latency_ms: 18,
      conversation_id: "voice-conv-1",
    });

    const audio = await voiceCloningAPI.synthesize("voice-sdk-1", {
      text: "Speak now",
      speed: 1.1,
      pitch: 1.0,
    });

    expect(audio.type).toBe("audio/wav");
    expect(audio.size).toBe(3);
  });

  it("lists cloned voices through the SDK client", async () => {
    sdkClient.listClonedVoices.mockResolvedValue({
      items: [
        {
          voice_id: "voice-1",
          display_name: "Voice One",
          language: "en",
          created_at: "2026-02-20T00:00:00Z",
          embedding_dim: 512,
          owner: "owner-1",
          metadata: {},
        },
      ],
      count: 1,
    });

    const voices = await voiceCloningAPI.listVoices("ignored-owner");

    expect(voices).toHaveLength(1);
    expect(voices[0].voice_id).toBe("voice-1");
    expect(sdkClient.listClonedVoices).toHaveBeenCalledTimes(1);
  });

  it("shows error toast and rethrows when listVoices fails", async () => {
    sdkClient.listClonedVoices.mockRejectedValue(new Error("list unavailable"));

    await expect(voiceCloningAPI.listVoices("owner-1")).rejects.toThrow("list unavailable");
    expect(toast.error).toHaveBeenCalledWith("list unavailable");
  });

  it("gets a cloned voice by id", async () => {
    sdkClient.getClonedVoice.mockResolvedValue({
      voice_id: "voice-2",
      display_name: "Voice Two",
      language: "fr",
      created_at: "2026-02-20T00:00:00Z",
      embedding_dim: 256,
      owner: "owner-2",
      metadata: { style: "warm" },
    });

    const voice = await voiceCloningAPI.getVoice("voice-2");

    expect(voice.voice_id).toBe("voice-2");
    expect(sdkClient.getClonedVoice).toHaveBeenCalledWith("voice-2");
  });

  it("deletes a cloned voice and shows success toast", async () => {
    sdkClient.deleteClonedVoice.mockResolvedValue({ ok: true });

    await expect(voiceCloningAPI.deleteVoice("voice-3", "owner-3")).resolves.toBeUndefined();

    expect(sdkClient.deleteClonedVoice).toHaveBeenCalledWith("voice-3");
    expect(toast.success).toHaveBeenCalledWith("Voice deleted successfully");
  });

  it("throws and shows toast when delete response is not ok", async () => {
    sdkClient.deleteClonedVoice.mockResolvedValue({ ok: false });

    await expect(voiceCloningAPI.deleteVoice("voice-4", "owner-4")).rejects.toBeInstanceOf(
      VoiceForgeError,
    );
    expect(toast.error).toHaveBeenCalledWith("Failed to delete voice");
  });

  it("maps non-wav synthesize responses to mpeg blobs", async () => {
    sdkClient.synthesizeWithClonedVoice.mockResolvedValue({
      voice_id: "voice-sdk-1",
      audio_b64: "AQID",
      audio_format: "mp3",
      latency_ms: 12,
      conversation_id: "voice-conv-2",
    });

    const audio = await voiceCloningAPI.synthesize("voice-sdk-1", {
      text: "Speak quickly",
      speed: 1.2,
      pitch: 1.0,
    });

    expect(audio.type).toBe("audio/mpeg");
    expect(audio.size).toBe(3);
  });

  it("converts audio blobs to base64 payload", async () => {
    const blob = new Blob(["abc"], { type: "text/plain" });

    const base64 = await voiceCloningAPI.audioToBase64(blob);

    expect(base64).toBe("YWJj");
  });

  it("returns true from healthCheck when list endpoint works", async () => {
    sdkClient.listClonedVoices.mockResolvedValue({ items: [], count: 0 });

    await expect(voiceCloningAPI.healthCheck()).resolves.toBe(true);
  });

  it("returns false from healthCheck when list endpoint fails", async () => {
    sdkClient.listClonedVoices.mockRejectedValue(new Error("service unavailable"));

    await expect(voiceCloningAPI.healthCheck()).resolves.toBe(false);
  });

  it("shows billing toast for sdk 402 errors", async () => {
    sdkClient.cloneVoice.mockRejectedValue(
      new VoiceForgeError("billing required", { status: 402, code: "billing_required" }),
    );

    await expect(
      voiceCloningAPI.cloneVoice({
        display_name: "Billable Voice",
        audio_base64: "AQID",
        language: "en",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Billing account is not active");
  });

  it("shows validation toast for sdk 422 errors", async () => {
    sdkClient.cloneVoice.mockRejectedValue(
      new VoiceForgeError("invalid sample duration", { status: 422, code: "validation_error" }),
    );

    await expect(
      voiceCloningAPI.cloneVoice({
        display_name: "Bad Voice",
        audio_base64: "AQID",
        language: "en",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Validation error: invalid sample duration");
  });

  it("shows not-found toast for sdk 404 errors", async () => {
    sdkClient.cloneVoice.mockRejectedValue(
      new VoiceForgeError("missing feature", { status: 404, code: "not_found" }),
    );

    await expect(
      voiceCloningAPI.cloneVoice({
        display_name: "Missing Voice",
        audio_base64: "AQID",
        language: "en",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Voice not found or feature disabled");
  });

  it("shows payload-too-large toast for sdk 413 errors", async () => {
    sdkClient.cloneVoice.mockRejectedValue(
      new VoiceForgeError("payload too large", { status: 413, code: "payload_too_large" }),
    );

    await expect(
      voiceCloningAPI.cloneVoice({
        display_name: "Oversized Voice",
        audio_base64: "AQID",
        language: "en",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Audio file is too large");
  });

  it("shows error toast and rethrows when getVoice fails", async () => {
    sdkClient.getClonedVoice.mockRejectedValue(new Error("voice not available"));

    await expect(voiceCloningAPI.getVoice("voice-missing")).rejects.toThrow("voice not available");
    expect(toast.error).toHaveBeenCalledWith("voice not available");
  });

  it("shows access denied toast when synthesize returns sdk 403", async () => {
    sdkClient.synthesizeWithClonedVoice.mockRejectedValue(
      new VoiceForgeError("forbidden", { status: 403, code: "forbidden" }),
    );

    await expect(
      voiceCloningAPI.synthesize("voice-locked", { text: "hi", speed: 1, pitch: 1 }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Access denied for voice cloning");
  });

  it("shows network fallback for unknown errors", async () => {
    sdkClient.cloneVoice.mockRejectedValue("socket hangup");

    await expect(
      voiceCloningAPI.cloneVoice({
        display_name: "Unknown Failure",
        audio_base64: "AQID",
        language: "en",
      }),
    ).rejects.toBe("socket hangup");

    expect(toast.error).toHaveBeenCalledWith("Network error. Please check your connection.");
  });
});
