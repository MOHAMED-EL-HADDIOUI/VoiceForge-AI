import { VoiceForgeError } from "@voiceforge/sdk";
import toast from "react-hot-toast";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { organizationsAPI } from "@/services/api/organizations";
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

describe("organizationsAPI", () => {
  const sdkClient = {
    getOrganizationUsage: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getVoiceForgeSdkClient).mockReturnValue(
      sdkClient as unknown as ReturnType<typeof getVoiceForgeSdkClient>,
    );
  });

  it("loads organization usage through the SDK client", async () => {
    sdkClient.getOrganizationUsage.mockResolvedValue({
      org_id: "org-web-1",
      generated_at: "2026-02-22T00:00:00Z",
      period: {
        name: "custom",
        window_days: 7,
        start: "2026-02-01T00:00:00Z",
        end: "2026-02-07T23:59:59.999999Z",
      },
      totals: {
        calls_period: 6,
        tokens_in_period: 12,
        tokens_out_period: 18,
        tokens_period: 30,
        cost_usd_period: 0.00007,
        conversations_period: 2,
        calls_today: 2,
        tokens_today: 10,
        conversations_total: 3,
      },
      members: {},
    });

    const response = await organizationsAPI.getUsage({
      orgId: "org-web-1",
      start: "2026-02-01",
      end: "2026-02-07",
    });

    expect(response.org_id).toBe("org-web-1");
    expect(sdkClient.getOrganizationUsage).toHaveBeenCalledWith("org-web-1", {
      period: undefined,
      start: "2026-02-01",
      end: "2026-02-07",
    });
  });

  it("rejects missing organization id before network calls", async () => {
    await expect(
      organizationsAPI.getUsage({
        orgId: "  ",
        period: "day",
      }),
    ).rejects.toThrow("Organization ID is required");
    expect(sdkClient.getOrganizationUsage).not.toHaveBeenCalled();
  });

  it("shows invalid request toast for sdk 400 errors", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("Invalid period", { status: 400, code: "bad_request" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Invalid request: Invalid period");
  });

  it("shows admin toast for sdk 403 errors", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("Forbidden", { status: 403, code: "forbidden" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Admin access is required for organization usage");
  });

  it("shows not found toast for sdk 404 errors", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("Missing org", { status: 404, code: "not_found" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-missing",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Organization not found");
  });

  it("shows validation toast for sdk 422 errors", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("start must be before end", { status: 422, code: "validation_error" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        start: "2026-02-10",
        end: "2026-02-01",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Validation error: start must be before end");
  });

  it("shows default sdk toast for unexpected status", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("Service unavailable", { status: 503, code: "service_unavailable" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Service unavailable");
  });

  it("uses fallback sdk message when error message is empty", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(
      new VoiceForgeError("", { status: 503, code: "service_unavailable" }),
    );

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(VoiceForgeError);

    expect(toast.error).toHaveBeenCalledWith("Organization usage request failed");
  });

  it("shows regular error message for generic Error", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue(new Error("Request timed out"));

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBeInstanceOf(Error);

    expect(toast.error).toHaveBeenCalledWith("Request timed out");
  });

  it("shows network error fallback for unknown rejections", async () => {
    sdkClient.getOrganizationUsage.mockRejectedValue("socket dropped");

    await expect(
      organizationsAPI.getUsage({
        orgId: "org-web-1",
        period: "day",
      }),
    ).rejects.toBe("socket dropped");

    expect(toast.error).toHaveBeenCalledWith("Network error. Please check your connection.");
  });
});
