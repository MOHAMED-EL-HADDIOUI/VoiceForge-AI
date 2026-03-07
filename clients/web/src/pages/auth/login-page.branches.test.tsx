import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import toast from "react-hot-toast";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "@/pages/auth/login-page";
import { login } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";

vi.mock("react-hot-toast", () => ({
  default: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

vi.mock("@/services/api/auth", () => ({
  login: vi.fn(),
}));

const sessionPayload = {
  accessToken: "token-login",
  tokenType: "Bearer",
  expiresAt: "2999-01-01T00:00:00Z",
  refreshExpiresAt: "2999-01-02T00:00:00Z",
  user: { email: "user@voiceforge.ai" },
};

function renderPage() {
  render(
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <LoginPage />
    </MemoryRouter>,
  );
}

describe("LoginPage error branches", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ session: null, hydrationComplete: true });
  });

  afterEach(() => {
    cleanup();
    useAuthStore.setState({ session: null, hydrationComplete: true });
  });

  it("shows validation error for invalid credentials format", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(login).not.toHaveBeenCalled();
    expect(toast.error).toHaveBeenCalledWith("Please enter a valid email and password");
  });

  it("shows invalid-credentials toast on 401", async () => {
    const user = userEvent.setup();
    vi.mocked(login).mockRejectedValue({
      response: { status: 401, data: { detail: "Unauthorized" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Invalid credentials. Check your email and password.");
      },
      { timeout: 10000 },
    );
  });

  it("shows rate-limit toast on 429", async () => {
    const user = userEvent.setup();
    vi.mocked(login).mockRejectedValue({
      response: { status: 429, data: { detail: "Too many requests" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Too many attempts. Please wait a moment.");
      },
      { timeout: 10000 },
    );
  });

  it("uses server detail when available for non-special statuses", async () => {
    const user = userEvent.setup();
    vi.mocked(login).mockRejectedValue({
      response: { status: 500, data: { detail: "Login backend unavailable" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Login backend unavailable");
      },
      { timeout: 10000 },
    );
  });

  it("uses fallback login message when detail is unavailable", async () => {
    const user = userEvent.setup();
    vi.mocked(login).mockRejectedValue({
      response: { status: 500, data: {} },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Login failed. Please try again.");
      },
      { timeout: 10000 },
    );
  });

  it("authenticates successfully and sets auth session", async () => {
    const user = userEvent.setup();
    vi.mocked(login).mockResolvedValue(sessionPayload);
    renderPage();

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(useAuthStore.getState().session?.accessToken).toBe("token-login");
        expect(toast.success).toHaveBeenCalledWith("Welcome back");
      },
      { timeout: 10000 },
    );
  });
});
