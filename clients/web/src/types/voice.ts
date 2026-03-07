export interface VoiceProfile {
  id: string;
  name: string;
  is_public: boolean;
  owner_id?: string;
  created_at?: string;
  updated_at?: string;
  enrollment_ids: string[];
  metadata?: Record<string, unknown>;
}

export interface CreateVoiceProfilePayload {
  name: string;
  enrollment_ids?: string[];
  seed_sample_b64?: string;
  is_public?: boolean;
  metadata?: Record<string, unknown>;
}

export interface VoiceProfileVisibilityPayload {
  is_public: boolean;
}

export interface VoicePreviewResponse {
  ok: boolean;
  profile_id: string;
  preview_text: string;
  audio_url?: string;
  audio_b64?: string;
}

export interface VoiceEnrollment {
  enrollment_id: string;
  user_id: string;
  content_type: string;
  sample_rate_hz?: number;
  sample_sha256: string;
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface CreateEnrollmentPayload {
  sample_b64: string;
  content_type?: string;
  sample_rate_hz?: number;
  metadata?: Record<string, unknown>;
}

export interface VoiceEnrollmentResponse {
  enrollment_id: string;
  user_id: string;
  content_type: string;
  sample_rate_hz?: number;
  sample_sha256: string;
  created_at: string;
}
