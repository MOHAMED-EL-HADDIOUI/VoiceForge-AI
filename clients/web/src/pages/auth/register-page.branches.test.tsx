import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import toast from "react-hot-toast";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import RegisterPage from "@/pages/auth/register-page";
import { register } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";

vi.mock("react-hot-toast", () => ({
  default: {
    error: vi.fn(),
    success: vi.fn(),
  },
}));

vi.mock("@/services/api/auth", () => ({
  register: vi.fn(),
}));

const sessionPayload = {
  accessToken: "token-register",
  tokenType: "Bearer",
  expiresAt: "2999-01-01T00:00:00Z",
  refreshExpiresAt: "2999-01-02T00:00:00Z",
  user: { email: "new@voiceforge.ai" },
};

function renderPage() {
  render(
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <RegisterPage />
    </MemoryRouter>,
  );
}

describe("RegisterPage error branches", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useAuthStore.setState({ session: null, hydrationComplete: true });
  });

  afterEach(() => {
    cleanup();
    useAuthStore.setState({ session: null, hydrationComplete: true });
  });

  it("shows schema validation message for mismatched passwords", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "different123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    expect(register).not.toHaveBeenCalled();
    expect(toast.error).toHaveBeenCalledWith("Passwords do not match");
  });

  it("shows duplicate-account toast on 409", async () => {
    const user = userEvent.setup();
    vi.mocked(register).mockRejectedValue({
      response: { status: 409, data: { detail: "already exists" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("This email is already registered.");
      },
      { timeout: 10000 },
    );
  });

  it("shows rate-limit toast on 429", async () => {
    const user = userEvent.setup();
    vi.mocked(register).mockRejectedValue({
      response: { status: 429, data: { detail: "rate limited" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Too many attempts. Please wait a moment.");
      },
      { timeout: 10000 },
    );
  });

  it("uses server detail for generic registration errors", async () => {
    const user = userEvent.setup();
    vi.mocked(register).mockRejectedValue({
      response: { status: 500, data: { detail: "Registration backend unavailable" } },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Registration backend unavailable");
      },
      { timeout: 10000 },
    );
  });

  it("uses fallback registration message when detail is unavailable", async () => {
    const user = userEvent.setup();
    vi.mocked(register).mockRejectedValue({
      response: { status: 500, data: {} },
    });
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(toast.error).toHaveBeenCalledWith("Registration failed. Please retry.");
      },
      { timeout: 10000 },
    );
  });

  it("registers successfully and stores session", async () => {
    const user = userEvent.setup();
    vi.mocked(register).mockResolvedValue(sessionPayload);
    renderPage();

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(useAuthStore.getState().session?.accessToken).toBe("token-register");
        expect(toast.success).toHaveBeenCalledWith("Account created");
      },
      { timeout: 10000 },
    );
  });
});
