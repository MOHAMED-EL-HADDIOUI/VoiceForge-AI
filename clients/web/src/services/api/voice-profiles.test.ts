import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/services/api/client";
import {
  createEnrollment,
  createVoiceProfile,
  deleteVoiceProfile,
  getVoiceProfile,
  listEnrollments,
  listMarketplaceProfiles,
  listVoiceProfiles,
  previewVoiceProfile,
  setVoiceProfileVisibility,
  updateVoiceProfile,
} from "@/services/api/voice-profiles";

vi.mock("@/services/api/client", () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

describe("voice-profiles api", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lists voice profiles and returns response items", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        items: [{ id: "profile-1", name: "Studio Narrator" }],
        count: 1,
      },
    });

    const profiles = await listVoiceProfiles();

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/profiles?limit=100");
    expect(profiles).toEqual([{ id: "profile-1", name: "Studio Narrator" }]);
  });

  it("returns an empty list when profile items are missing", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        count: 0,
      },
    });

    const profiles = await listVoiceProfiles(20);

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/profiles?limit=20");
    expect(profiles).toEqual([]);
  });

  it("gets a single voice profile by id", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: { id: "profile-2", name: "Warm Host" },
    });

    const profile = await getVoiceProfile("profile-2");

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/profiles/profile-2");
    expect(profile).toEqual({ id: "profile-2", name: "Warm Host" });
  });

  it("creates a voice profile", async () => {
    const payload = {
      name: "New Voice",
      enrollment_id: "enroll-1",
      language: "en",
      description: "Podcast tone",
      is_public: true,
      metadata: { style: "confident" },
    };
    vi.mocked(apiClient.post).mockResolvedValue({
      data: { id: "profile-3", ...payload },
    });

    const profile = await createVoiceProfile(payload);

    expect(apiClient.post).toHaveBeenCalledWith("/v1/voice/profiles", payload);
    expect(profile.id).toBe("profile-3");
  });

  it("updates voice profile visibility", async () => {
    const payload = { is_public: false };
    vi.mocked(apiClient.post).mockResolvedValue({
      data: { id: "profile-4", is_public: false },
    });

    const updated = await setVoiceProfileVisibility("profile-4", payload);

    expect(apiClient.post).toHaveBeenCalledWith("/v1/voice/profiles/profile-4/visibility", payload);
    expect(updated).toEqual({ id: "profile-4", is_public: false });
  });

  it("lists marketplace profiles", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        items: [{ id: "market-1", name: "Commercial Voice" }],
        count: 1,
      },
    });

    const profiles = await listMarketplaceProfiles(5);

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/marketplace/profiles?limit=5");
    expect(profiles).toEqual([{ id: "market-1", name: "Commercial Voice" }]);
  });

  it("returns empty marketplace list when items are missing", async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        count: 0,
      },
    });

    const profiles = await listMarketplaceProfiles();

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/marketplace/profiles?limit=100");
    expect(profiles).toEqual([]);
  });

  it("previews a profile with optional text payload", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({
      data: { audio_b64: "AQID", content_type: "audio/wav" },
    });

    const preview = await previewVoiceProfile("profile-5", "Read this sample");

    expect(apiClient.post).toHaveBeenCalledWith("/v1/voice/profiles/profile-5/preview", {
      text: "Read this sample",
    });
    expect(preview).toEqual({ audio_b64: "AQID", content_type: "audio/wav" });
  });

  it("previews a profile without custom text", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({
      data: { audio_b64: "AQID", content_type: "audio/mpeg" },
    });

    await previewVoiceProfile("profile-6");

    expect(apiClient.post).toHaveBeenCalledWith("/v1/voice/profiles/profile-6/preview", undefined);
  });

  it("creates enrollment records", async () => {
    const payload = {
      sample_b64: "AQID",
      content_type: "audio/wav",
      sample_rate_hz: 16000,
      metadata: { source: "mic" },
    };
    vi.mocked(apiClient.post).mockResolvedValue({
      data: { enrollment_id: "enroll-2", created_at: "2026-02-22T00:00:00Z" },
    });

    const response = await createEnrollment(payload);

    expect(apiClient.post).toHaveBeenCalledWith("/v1/voice/enrollment", payload);
    expect(response.enrollment_id).toBe("enroll-2");
  });

  it("deletes a voice profile", async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({});

    await deleteVoiceProfile("profile-7");

    expect(apiClient.delete).toHaveBeenCalledWith("/v1/voice/profiles/profile-7");
  });

  it("lists enrollment items and supports empty fallback", async () => {
    vi.mocked(apiClient.get).mockResolvedValueOnce({
      data: {
        items: [{ enrollment_id: "enroll-3", created_at: "2026-02-22T00:00:00Z", content_type: "audio/wav" }],
      },
    });
    vi.mocked(apiClient.get).mockResolvedValueOnce({
      data: {},
    });

    const withItems = await listEnrollments();
    const empty = await listEnrollments();

    expect(apiClient.get).toHaveBeenCalledWith("/v1/voice/enrollment");
    expect(withItems).toEqual([
      { enrollment_id: "enroll-3", created_at: "2026-02-22T00:00:00Z", content_type: "audio/wav" },
    ]);
    expect(empty).toEqual([]);
  });

  it("updates voice profile metadata", async () => {
    const payload = { name: "Renamed Voice", metadata: { tone: "bright" } };
    vi.mocked(apiClient.patch).mockResolvedValue({
      data: { id: "profile-8", ...payload },
    });

    const updated = await updateVoiceProfile("profile-8", payload);

    expect(apiClient.patch).toHaveBeenCalledWith("/v1/voice/profiles/profile-8", payload);
    expect(updated).toEqual({ id: "profile-8", ...payload });
  });
});
