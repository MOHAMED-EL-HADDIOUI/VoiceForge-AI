export class VoiceForgeError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor(message: string, options?: { status?: number; code?: string; details?: unknown }) {
    super(message);
    this.name = "VoiceForgeError";
    this.status = options?.status ?? 0;
    this.code = options?.code ?? "voiceforge_error";
    this.details = options?.details;
  }
}
