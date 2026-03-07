import {
  VoiceForgeError,
  type OrganizationUsageQueryOptions,
  type OrganizationUsageResponse,
} from "@voiceforge/sdk";
import toast from "react-hot-toast";

import { getVoiceForgeSdkClient } from "@/services/api/sdkClient";

export interface OrganizationUsageRequest extends OrganizationUsageQueryOptions {
  orgId: string;
}

class OrganizationsAPI {
  private static showError(error: unknown): void {
    if (error instanceof VoiceForgeError) {
      const message = error.message || "Organization usage request failed";
      switch (error.status) {
        case 400:
          toast.error(`Invalid request: ${message}`);
          return;
        case 403:
          toast.error("Admin access is required for organization usage");
          return;
        case 404:
          toast.error("Organization not found");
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

  async getUsage(request: OrganizationUsageRequest): Promise<OrganizationUsageResponse> {
    const orgId = request.orgId.trim();
    if (!orgId) {
      throw new Error("Organization ID is required");
    }
    try {
      return await getVoiceForgeSdkClient().getOrganizationUsage(orgId, {
        period: request.period,
        start: request.start,
        end: request.end,
      });
    } catch (error) {
      OrganizationsAPI.showError(error);
      throw error;
    }
  }
}

export const organizationsAPI = new OrganizationsAPI();
