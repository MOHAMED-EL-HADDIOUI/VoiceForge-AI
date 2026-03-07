import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { OrganizationUsageResponse } from "@voiceforge/sdk";

import OrganizationUsagePage from "@/pages/analytics/organization-usage-page";

const { getUsageMock } = vi.hoisted(() => ({
  getUsageMock: vi.fn(),
}));

vi.mock("@/services/api/organizations", () => ({
  organizationsAPI: {
    getUsage: getUsageMock,
  },
}));

function buildUsagePayload(): OrganizationUsageResponse {
  return {
    org_id: "org-web-usage",
    generated_at: "2026-02-22T00:00:00Z",
    period: {
      name: "day" as "day" | "week" | "month" | "custom",
      window_days: 1,
      start: "2026-02-22T00:00:00Z",
      end: "2026-02-22T00:00:00Z",
    },
    totals: {
      calls_period: 4,
      tokens_in_period: 10,
      tokens_out_period: 15,
      tokens_period: 25,
      cost_usd_period: 0.00007,
      conversations_period: 2,
      calls_today: 3,
      tokens_today: 15,
      conversations_total: 3,
    },
    members: {
      "api:kid-owner": {
        role: "owner",
        calls_period: 4,
        tokens_in_period: 10,
        tokens_out_period: 15,
        tokens_period: 25,
        cost_usd_period: 0.00007,
        conversations_period: 2,
        calls_today: 3,
        tokens_today: 15,
        conversations_total: 3,
        last_activity_at: "2026-02-22T00:00:00Z",
      },
    },
  } as OrganizationUsageResponse;
}

describe("OrganizationUsagePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it("loads organization usage for preset periods", async () => {
    const user = userEvent.setup();
    getUsageMock.mockResolvedValue(buildUsagePayload());

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    await waitFor(() => {
      expect(getUsageMock).toHaveBeenCalledWith({
        orgId: "org-web-usage",
        period: "day",
      });
    });
    expect(screen.getByText("api:kid-owner")).toBeInTheDocument();
    expect(screen.getByText("Member Breakdown")).toBeInTheDocument();
  });

  it("loads organization usage with custom start and end range", async () => {
    const user = userEvent.setup();
    const payload = buildUsagePayload();
    payload.period.name = "custom";
    payload.period.window_days = 7;
    getUsageMock.mockResolvedValue(payload);

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.selectOptions(screen.getByLabelText("Period"), "custom");
    await user.clear(screen.getByLabelText("Start"));
    await user.type(screen.getByLabelText("Start"), "2026-02-01");
    await user.clear(screen.getByLabelText("End"));
    await user.type(screen.getByLabelText("End"), "2026-02-07");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    await waitFor(() => {
      expect(getUsageMock).toHaveBeenCalledWith({
        orgId: "org-web-usage",
        start: "2026-02-01",
        end: "2026-02-07",
      });
    });
  });

  it("shows client validation error when organization id is empty", async () => {
    const user = userEvent.setup();

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    expect(screen.getByText("Organization ID is required")).toBeInTheDocument();
    expect(getUsageMock).not.toHaveBeenCalled();
  });

  it("shows service error message when loading usage fails with an Error", async () => {
    const user = userEvent.setup();
    getUsageMock.mockRejectedValue(new Error("service unavailable"));

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    expect(await screen.findByText("service unavailable")).toBeInTheDocument();
    expect(screen.queryByText("Member Breakdown")).not.toBeInTheDocument();
  });

  it("falls back to generic message when loading usage fails with a non-Error value", async () => {
    const user = userEvent.setup();
    getUsageMock.mockRejectedValue("boom");

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    expect(await screen.findByText("Failed to load organization usage")).toBeInTheDocument();
    expect(screen.queryByText("Member Breakdown")).not.toBeInTheDocument();
  });

  it("renders N/A for missing or invalid timestamps", async () => {
    const user = userEvent.setup();
    const payload = buildUsagePayload();
    payload.generated_at = "";
    payload.members["api:kid-owner"].last_activity_at = "not-a-date";
    getUsageMock.mockResolvedValue(payload);

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    expect(await screen.findByText("Last generated N/A")).toBeInTheDocument();
    expect(screen.getAllByText("N/A").length).toBeGreaterThanOrEqual(1);
  });

  it("renders empty-members message when usage payload has no members", async () => {
    const user = userEvent.setup();
    const payload = buildUsagePayload();
    payload.members = {};
    getUsageMock.mockResolvedValue(payload);

    render(<OrganizationUsagePage />);

    await user.clear(screen.getByLabelText("Organization ID"));
    await user.type(screen.getByLabelText("Organization ID"), "org-web-usage");
    await user.click(screen.getByRole("button", { name: "Load Usage" }));

    expect(await screen.findByText("No organization member usage found for this window.")).toBeInTheDocument();
  });
});
