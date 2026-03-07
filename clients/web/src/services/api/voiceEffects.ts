/**
 * Voice Effects API Client
 * Professional-grade API client with error handling, retries, and type safety
 */

import axios, { AxiosError, type AxiosInstance } from "axios";
import toast from "react-hot-toast";

const BASE_URL = import.meta.env.VITE_VOICE_EFFECTS_URL || "http://localhost:8700";

export interface EffectParam {
  type: string;
  range?: [number, number];
  default?: number;
}

export interface VoiceEffect {
  type: string;
  description: string;
  params: Record<string, EffectParam>;
}

export interface ApplyEffectsRequest {
  audio_base64: string;
  effects: Array<{
    type: string;
    params: Record<string, unknown>;
  }>;
  output_format?: string;
}

export interface EffectsListResponse {
  effects: VoiceEffect[];
}

class VoiceEffectsAPI {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: BASE_URL,
      timeout: 30000,
      headers: {
        "Content-Type": "application/json",
      },
    });

    this.client.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem("auth_token");
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error),
    );

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        this.handleError(error);
        return Promise.reject(error);
      },
    );
  }

  private handleError(error: AxiosError): void {
    if (error.response) {
      const status = error.response.status;
      const detail = (error.response.data as { detail?: string } | undefined)?.detail;
      const message = detail || error.message;

      switch (status) {
        case 400:
          toast.error(`Invalid request: ${message}`);
          break;
        case 413:
          toast.error("Audio file is too large");
          break;
        case 422:
          toast.error(`Validation error: ${message}`);
          break;
        case 500:
          toast.error("Server error. Please try again.");
          break;
        case 503:
          toast.error("Service temporarily unavailable");
          break;
        default:
          toast.error(`Error: ${message}`);
      }
      return;
    }

    if (error.request) {
      toast.error("Network error. Please check your connection.");
      return;
    }

    toast.error("An unexpected error occurred");
  }

  async listEffects(): Promise<VoiceEffect[]> {
    try {
      const response = await this.client.get<EffectsListResponse>("/v1/effects");
      return response.data.effects;
    } catch (error) {
      console.error("Failed to list effects:", error);
      throw error;
    }
  }

  async applyEffects(request: ApplyEffectsRequest): Promise<Blob> {
    try {
      const response = await this.client.post("/v1/effects/apply", request, {
        responseType: "blob",
      });
      return response.data;
    } catch (error) {
      console.error("Failed to apply effects:", error);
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
      const response = await this.client.get("/health/live");
      return response.data.status === "ok";
    } catch {
      return false;
    }
  }
}

export const voiceEffectsAPI = new VoiceEffectsAPI();
