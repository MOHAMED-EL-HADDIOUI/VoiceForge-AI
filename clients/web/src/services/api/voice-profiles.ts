import { apiClient } from "@/services/api/client";
import type {
    CreateVoiceProfilePayload,
    VoicePreviewResponse,
    VoiceProfile,
    VoiceProfileVisibilityPayload,
} from "@/types/voice";

export async function listVoiceProfiles(limit = 100): Promise<VoiceProfile[]> {
    const response = await apiClient.get<{ items: VoiceProfile[]; count: number }>(
        `/v1/voice/profiles?limit=${limit}`,
    );
    return response.data.items ?? [];
}

export async function getVoiceProfile(profileId: string): Promise<VoiceProfile> {
    const response = await apiClient.get<VoiceProfile>(`/v1/voice/profiles/${profileId}`);
    return response.data;
}

export async function createVoiceProfile(payload: CreateVoiceProfilePayload): Promise<VoiceProfile> {
    const response = await apiClient.post<VoiceProfile>("/v1/voice/profiles", payload);
    return response.data;
}

export async function setVoiceProfileVisibility(
    profileId: string,
    payload: VoiceProfileVisibilityPayload,
): Promise<VoiceProfile> {
    const response = await apiClient.post<VoiceProfile>(`/v1/voice/profiles/${profileId}/visibility`, payload);
    return response.data;
}

export async function listMarketplaceProfiles(limit = 100): Promise<VoiceProfile[]> {
    const response = await apiClient.get<{ items: VoiceProfile[]; count: number }>(
        `/v1/voice/marketplace/profiles?limit=${limit}`,
    );
    return response.data.items ?? [];
}

export async function previewVoiceProfile(profileId: string, text?: string): Promise<VoicePreviewResponse> {
    const payload = text ? { text } : undefined;
    const response = await apiClient.post<VoicePreviewResponse>(`/v1/voice/profiles/${profileId}/preview`, payload);
    return response.data;
}

export async function createEnrollment(payload: {
    sample_b64: string;
    content_type?: string;
    sample_rate_hz?: number;
    metadata?: Record<string, unknown>;
}): Promise<{ enrollment_id: string; created_at: string }> {
    const response = await apiClient.post<{ enrollment_id: string; created_at: string }>(
        "/v1/voice/enrollment",
        payload,
    );
    return response.data;
}

export async function deleteVoiceProfile(profileId: string): Promise<void> {
    await apiClient.delete(`/v1/voice/profiles/${profileId}`);
}

export async function listEnrollments(): Promise<
    Array<{ enrollment_id: string; created_at: string; content_type: string }>
> {
    const response = await apiClient.get<{
        items: Array<{ enrollment_id: string; created_at: string; content_type: string }>;
    }>("/v1/voice/enrollment");
    return response.data.items ?? [];
}

export async function updateVoiceProfile(
    profileId: string,
    payload: Partial<{ name: string; is_public: boolean; metadata: Record<string, unknown> }>,
): Promise<VoiceProfile> {
    const response = await apiClient.patch<VoiceProfile>(`/v1/voice/profiles/${profileId}`, payload);
    return response.data;
}
