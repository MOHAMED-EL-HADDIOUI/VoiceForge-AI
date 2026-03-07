import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import toast from "react-hot-toast";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const logoutMock = vi.fn();

vi.mock("react-hot-toast", () => ({
  default: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

vi.mock("@/services/api/auth", () => ({
  logout: (...args: unknown[]) => logoutMock(...args),
}));

vi.mock("@/components/command-palette", () => ({
  CommandPalette: () => null,
}));

vi.mock("@/components/layout/app-shell", () => ({
  AppShell: ({
    title,
    children,
    onLogout,
  }: {
    title: string;
    children: ReactNode;
    onLogout: () => Promise<void>;
  }) => (
    <div>
      <h1>{title}</h1>
      <button type="button" onClick={() => void onLogout()}>
        Logout
      </button>
      {children}
    </div>
  ),
}));

vi.mock("@/pages/auth/login-page", () => ({
  default: () => <h1>Sign in</h1>,
}));

vi.mock("@/pages/chat/chat-page", () => ({
  default: () => <div>Chat Workspace</div>,
}));

vi.mock("@/pages/dashboard/dashboard-page", () => ({
  default: () => <div>Dashboard Workspace</div>,
}));

vi.mock("@/pages/profile/profile-page", () => ({
  default: () => <div>Profile Workspace</div>,
}));

vi.mock("@/pages/settings/settings-page", () => ({
  default: () => <div>Settings Workspace</div>,
}));

vi.mock("@/pages/analytics/analytics-page", () => ({
  default: () => <div>Analytics Workspace</div>,
}));

vi.mock("@/pages/analytics/organization-usage-page", () => ({
  default: () => (
    <section>
      <h2>Organization Usage</h2>
      <button type="button">Load Usage</button>
    </section>
  ),
}));

vi.mock("@/pages/voice/marketplace-page", () => ({
  default: () => <div>Marketplace Workspace</div>,
}));

vi.mock("@/pages/voice/voice-cloning-page", () => ({
  default: () => <div>Cloning Workspace</div>,
}));

vi.mock("@/pages/voice/create-profile-page", () => ({
  default: () => <div>Create Workspace</div>,
}));

vi.mock("@/pages/voice/my-profiles-page", () => ({
  default: () => <div>My Profiles Workspace</div>,
}));

vi.mock("@/pages/voice/profile-detail-page", () => ({
  default: () => <div>Profile Detail Workspace</div>,
}));

vi.mock("@/pages/voice/edit-profile-page", () => ({
  default: () => <div>Edit Profile Workspace</div>,
}));

import { AppRouter } from "@/app/router";
import { AUTH_EXPIRED_EVENT } from "@/lib/auth-events";
import { useAuthStore } from "@/store/auth-store";

function setAuthenticatedSession(): void {
  useAuthStore.setState({
    session: {
      accessToken: "token-live",
      tokenType: "Bearer",
      expiresAt: "2999-01-01T00:00:00Z",
      refreshExpiresAt: "2999-01-02T00:00:00Z",
      user: { email: "user@voiceforge.ai" },
    },
    hydrationComplete: true,
  });
}

describe("AppRouter auth expiry", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    logoutMock.mockResolvedValue(undefined);
    setAuthenticatedSession();
  });

  afterEach(() => {
    cleanup();
  });

  it("redirects to login when auth expiry event is fired", async () => {
    const addEventListenerSpy = vi.spyOn(window, "addEventListener");

    render(
      <MemoryRouter
        initialEntries={["/chat"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Chat Workspace")).toBeInTheDocument();
    await waitFor(() => {
      expect(addEventListenerSpy).toHaveBeenCalledWith(AUTH_EXPIRED_EVENT, expect.any(Function));
    });

    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));

    expect(await screen.findByRole("heading", { name: "Sign in" }, { timeout: 10000 })).toBeInTheDocument();
    expect(useAuthStore.getState().session).toBeNull();
  });

  it("shows route fallback while auth hydration is incomplete", async () => {
    useAuthStore.setState({ session: null, hydrationComplete: false });

    render(
      <MemoryRouter
        initialEntries={["/chat"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Loading...")).toBeInTheDocument();
  });

  it("logs out from protected layout and navigates to login", async () => {
    const user = userEvent.setup();

    render(
      <MemoryRouter
        initialEntries={["/chat"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Chat Workspace")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Logout" }));

    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState().session).toBeNull();
    expect(toast.success).toHaveBeenCalledWith("Logged out");
    expect(await screen.findByRole("heading", { name: "Sign in" }, { timeout: 10000 })).toBeInTheDocument();
  });

  it("still logs out locally when logout request fails", async () => {
    const user = userEvent.setup();
    logoutMock.mockRejectedValueOnce(new Error("request failed"));

    render(
      <MemoryRouter
        initialEntries={["/chat"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Chat Workspace")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Logout" }));

    expect(logoutMock).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState().session).toBeNull();
    expect(toast.success).toHaveBeenCalledWith("Logged out");
    expect(await screen.findByRole("heading", { name: "Sign in" }, { timeout: 10000 })).toBeInTheDocument();
  });

  it("does not show auth-expiry toast when already on login route", async () => {
    const addEventListenerSpy = vi.spyOn(window, "addEventListener");
    window.history.pushState({}, "", "/login");

    render(
      <MemoryRouter
        initialEntries={["/login"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    await waitFor(() => {
      expect(addEventListenerSpy).toHaveBeenCalledWith(AUTH_EXPIRED_EVENT, expect.any(Function));
    });

    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));

    expect(toast.error).not.toHaveBeenCalled();
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    window.history.pushState({}, "", "/");
  });

  it.each([
    ["/dashboard", "Dashboard"],
    ["/profile", "Profile"],
    ["/settings", "Settings"],
    ["/analytics", "Analytics"],
    ["/voice/marketplace", "Voice Marketplace"],
    ["/voice/cloning", "Voice Cloning"],
    ["/voice/create", "Create Voice"],
    ["/voice/my-profiles", "My Voices"],
    ["/voice/profile/profile-1", "Voice Profile"],
    ["/voice/profile/profile-1/edit", "Voice Profile"],
    ["/chat", "Voice Chat"],
  ])("maps route %s to title %s", async (route, title) => {
    render(
      <MemoryRouter
        initialEntries={[route]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByText(title, {}, { timeout: 10000 })).toBeInTheDocument();
  });

  it("renders organization usage protected route", async () => {
    render(
      <MemoryRouter
        initialEntries={["/analytics/organization-usage"]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("button", { name: "Load Usage" })).toBeInTheDocument();
    expect(screen.getAllByText("Organization Usage").length).toBeGreaterThan(0);
  });
});
