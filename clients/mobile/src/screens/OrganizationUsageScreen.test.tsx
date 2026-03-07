import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";

import { OrganizationUsageScreen } from "./OrganizationUsageScreen";

const mockShowToast = jest.fn();
const mockGetOrganizationUsage = jest.fn();

jest.mock("../components/ToastProvider", () => ({
  useToast: () => ({
    showToast: mockShowToast,
  }),
}));

jest.mock("../services/voiceforge", () => ({
  getOrganizationUsage: (...args: unknown[]) => mockGetOrganizationUsage(...args),
}));

function buildScreenProps() {
  return {
    navigation: {
      navigate: jest.fn(),
      setOptions: jest.fn(),
      goBack: jest.fn(),
    } as never,
    route: {
      key: "OrganizationUsage-1",
      name: "OrganizationUsage",
      params: undefined,
    } as never,
  };
}

function usagePayload() {
  return {
    org_id: "org-mobile-usage",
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
      calls_today: 2,
      tokens_today: 11,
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
        calls_today: 2,
        tokens_today: 11,
        conversations_total: 3,
        last_activity_at: "2026-02-22T00:00:00Z",
      },
    },
  };
}

describe("OrganizationUsageScreen", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("loads usage for preset day period", async () => {
    mockGetOrganizationUsage.mockResolvedValue(usagePayload());

    render(<OrganizationUsageScreen {...buildScreenProps()} />);

    fireEvent.changeText(screen.getByPlaceholderText("org_123"), "org-mobile-usage");
    fireEvent.press(screen.getByText("Load Usage"));

    await waitFor(() => {
      expect(mockGetOrganizationUsage).toHaveBeenCalledWith("org-mobile-usage", { period: "day" });
    });
    expect(screen.getByText("api:kid-owner")).toBeTruthy();
    expect(mockShowToast).toHaveBeenCalledWith({ message: "Organization usage updated", tone: "success" });
  });

  it("loads usage for custom start and end range", async () => {
    const payload = usagePayload();
    payload.period.name = "custom";
    payload.period.window_days = 7;
    mockGetOrganizationUsage.mockResolvedValue(payload);

    render(<OrganizationUsageScreen {...buildScreenProps()} />);

    fireEvent.changeText(screen.getByPlaceholderText("org_123"), "org-mobile-usage");
    fireEvent.press(screen.getByText("Custom"));
    fireEvent.changeText(screen.getByPlaceholderText("2026-02-01"), "2026-02-10");
    fireEvent.changeText(screen.getByPlaceholderText("2026-02-07"), "2026-02-16");
    fireEvent.press(screen.getByText("Load Usage"));

    await waitFor(() => {
      expect(mockGetOrganizationUsage).toHaveBeenCalledWith("org-mobile-usage", {
        start: "2026-02-10",
        end: "2026-02-16",
      });
    });
  });

  it("shows validation error when org id is empty", async () => {
    render(<OrganizationUsageScreen {...buildScreenProps()} />);

    fireEvent.changeText(screen.getByPlaceholderText("org_123"), "   ");
    fireEvent.press(screen.getByText("Load Usage"));

    expect(mockGetOrganizationUsage).not.toHaveBeenCalled();
    expect(screen.getByText("Organization ID is required")).toBeTruthy();
    expect(mockShowToast).toHaveBeenCalledWith({ message: "Organization ID is required", tone: "error" });
  });
});
