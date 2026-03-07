/**
 * Voice Service
 * Handles voice recording, transcription, and synthesis
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export interface TranscriptionResult {
  text: string;
  language?: string;
  duration?: number;
}

export interface SynthesisOptions {
  voice?: string;
  speed?: number;
  pitch?: number;
}

export class VoiceService {
  private apiKey: string | null = null;

  constructor(apiKey?: string) {
    this.apiKey = apiKey || import.meta.env.VITE_API_KEY || null;
  }

  /**
   * Set API key for authenticated requests
   */
  setApiKey(apiKey: string): void {
    this.apiKey = apiKey;
  }

  /**
   * Get headers for API requests
   */
  private getHeaders(): HeadersInit {
    const headers: HeadersInit = {
      "Content-Type": "application/json",
    };

    if (this.apiKey) {
      headers["X-API-Key"] = this.apiKey;
    }

    return headers;
  }

  /**
   * Transcribe audio to text using ASR service
   */
  async transcribe(audioBlob: Blob): Promise<TranscriptionResult> {
    const formData = new FormData();
    formData.append("file", audioBlob, "recording.webm");
    formData.append("model", "whisper-1");

    const response = await fetch(`${API_BASE_URL}/v1/audio/transcriptions`, {
      method: "POST",
      headers: {
        ...(this.apiKey && { "X-API-Key": this.apiKey }),
      },
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: "Transcription failed" }));
      throw new Error(error.error || "Transcription failed");
    }

    const data = await response.json();
    return {
      text: data.text,
      language: data.language,
      duration: data.duration,
    };
  }

  /**
   * Generate speech from text using TTS service
   */
  async synthesize(text: string, options: SynthesisOptions = {}): Promise<Blob> {
    const response = await fetch(`${API_BASE_URL}/v1/audio/speech`, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({
        model: "tts-1",
        input: text,
        voice: options.voice || "alloy",
        speed: options.speed || 1.0,
      }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ error: "Speech synthesis failed" }));
      throw new Error(error.error || "Speech synthesis failed");
    }

    return await response.blob();
  }

  /**
   * Send message to conversation API
   */
  async sendMessage(
    conversationId: string,
    message: string,
    options: {
      preferredModels?: {
        conversation?: string;
        asr?: string;
        tts?: string;
      };
      requestId?: string;
    } = {}
  ): Promise<{
    conversationId: string;
    responseText: string;
    latencyMs: number;
    selectedModels: {
      conversation: string;
      asr: string;
      tts: string;
    };
  }> {
    const response = await fetch(`${API_BASE_URL}/v1/conversations/turn`, {
      method: "POST",
      headers: this.getHeaders(),
      body: JSON.stringify({
        conversation_id: conversationId,
        message,
        preferred_models: options.preferredModels,
        request_id: options.requestId,
      }),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Failed to send message" }));
      throw new Error(error.detail || "Failed to send message");
    }

    const data = await response.json();
    return {
      conversationId: data.conversation_id,
      responseText: data.response_text,
      latencyMs: data.latency_ms,
      selectedModels: data.selected_models,
    };
  }

  /**
   * Get conversation history
   */
  async getConversation(conversationId: string): Promise<{
    sessionId: string;
    conversationId: string;
    turns: Array<{
      role: string;
      text: string;
      timestamp: string;
    }>;
    title: string;
  }> {
    const response = await fetch(`${API_BASE_URL}/v1/conversations/${conversationId}`, {
      method: "GET",
      headers: this.getHeaders(),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Failed to get conversation" }));
      throw new Error(error.detail || "Failed to get conversation");
    }

    return await response.json();
  }

  /**
   * List all conversations
   */
  async listConversations(limit: number = 20): Promise<
    Array<{
      conversationId: string;
      title: string;
      updatedAt: string;
    }>
  > {
    const response = await fetch(`${API_BASE_URL}/v1/conversations?limit=${limit}`, {
      method: "GET",
      headers: this.getHeaders(),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Failed to list conversations" }));
      throw new Error(error.detail || "Failed to list conversations");
    }

    const data = await response.json();
    return data.conversations;
  }

  /**
   * Delete conversation
   */
  async deleteConversation(conversationId: string): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/v1/conversations/${conversationId}`, {
      method: "DELETE",
      headers: this.getHeaders(),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Failed to delete conversation" }));
      throw new Error(error.detail || "Failed to delete conversation");
    }
  }

  /**
   * Complete voice workflow: record → transcribe → respond → synthesize
   */
  async processVoiceInput(
    audioBlob: Blob,
    conversationId: string
  ): Promise<{
    transcription: string;
    response: string;
    audioResponse: Blob;
    latencyMs: number;
  }> {
    // Step 1: Transcribe audio
    const transcription = await this.transcribe(audioBlob);

    // Step 2: Send to conversation API
    const conversation = await this.sendMessage(conversationId, transcription.text);

    // Step 3: Synthesize response
    const audioResponse = await this.synthesize(conversation.responseText);

    return {
      transcription: transcription.text,
      response: conversation.responseText,
      audioResponse,
      latencyMs: conversation.latencyMs,
    };
  }
}

// Singleton instance
export const voiceService = new VoiceService();
