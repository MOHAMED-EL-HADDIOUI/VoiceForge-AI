import {
  VoiceForgeError,
  type ClonedVoice,
  type VoiceCloneCreateRequest,
  type VoiceCloneCreateResponse,
  type VoiceCloneSynthesizeRequest,
} from "@voiceforge/sdk";
import toast from "react-hot-toast";

import { getVoiceForgeSdkClient } from "@/services/api/sdkClient";

export type { ClonedVoice };

export interface CloneVoiceRequest extends VoiceCloneCreateRequest {
  owner?: string;
}

export type SynthesizeRequest = VoiceCloneSynthesizeRequest;

function base64ToBlob(payload: string, mimeType: string): Blob {
  const decoded = atob(payload);
  const bytes = new Uint8Array(decoded.length);
  for (let index = 0; index < decoded.length; index += 1) {
    bytes[index] = decoded.charCodeAt(index);
  }
  return new Blob([bytes], { type: mimeType });
}

class VoiceCloningAPI {
  private static showError(error: unknown): void {
    if (error instanceof VoiceForgeError) {
      const message = error.message || "Voice cloning request failed";
      switch (error.status) {
        case 402:
          toast.error("Billing account is not active");
          return;
        case 403:
          toast.error("Access denied for voice cloning");
          return;
        case 404:
          toast.error("Voice not found or feature disabled");
          return;
        case 413:
          toast.error("Audio file is too large");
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

  private static toClonedVoice(response: VoiceCloneCreateResponse): ClonedVoice {
    return {
      voice_id: response.voice_id,
      display_name: response.display_name,
      language: response.language,
      created_at: response.created_at,
      embedding_dim: response.embedding_dim,
      owner: "",
      metadata: {},
    };
  }

  async cloneVoice(request: CloneVoiceRequest): Promise<ClonedVoice> {
    const { owner: _owner, ...payload } = request;
    try {
      const response = await getVoiceForgeSdkClient().cloneVoice(payload);
      toast.success("Voice cloned successfully");
      return VoiceCloningAPI.toClonedVoice(response);
    } catch (error) {
      VoiceCloningAPI.showError(error);
      throw error;
    }
  }

  async listVoices(_owner?: string): Promise<ClonedVoice[]> {
    try {
      const response = await getVoiceForgeSdkClient().listClonedVoices();
      return response.items;
    } catch (error) {
      VoiceCloningAPI.showError(error);
      throw error;
    }
  }

  async getVoice(voiceId: string): Promise<ClonedVoice> {
    try {
      return await getVoiceForgeSdkClient().getClonedVoice(voiceId);
    } catch (error) {
      VoiceCloningAPI.showError(error);
      throw error;
    }
  }

  async deleteVoice(voiceId: string, _owner: string): Promise<void> {
    try {
      const response = await getVoiceForgeSdkClient().deleteClonedVoice(voiceId);
      if (!response.ok) {
        throw new VoiceForgeError("Failed to delete voice");
      }
      toast.success("Voice deleted successfully");
    } catch (error) {
      VoiceCloningAPI.showError(error);
      throw error;
    }
  }

  async synthesize(voiceId: string, request: SynthesizeRequest): Promise<Blob> {
    try {
      const response = await getVoiceForgeSdkClient().synthesizeWithClonedVoice(voiceId, request);
      const mimeType = response.audio_format.toLowerCase() === "wav" ? "audio/wav" : "audio/mpeg";
      return base64ToBlob(response.audio_b64, mimeType);
    } catch (error) {
      VoiceCloningAPI.showError(error);
      throw error;
    }
  }

  async audioToBase64(file: File | Blob): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const base64 = (reader.result as string).split(",")[1];
        resolve(base64);
      };
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  async healthCheck(): Promise<boolean> {
    try {
      await getVoiceForgeSdkClient().listClonedVoices();
      return true;
    } catch {
      return false;
    }
  }
}

export const voiceCloningAPI = new VoiceCloningAPI();
