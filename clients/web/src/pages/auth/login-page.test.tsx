import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import LoginPage from "@/pages/auth/login-page";
import { useAuthStore } from "@/store/auth-store";

describe("LoginPage", () => {
  it("authenticates with valid credentials", async () => {
    const user = userEvent.setup();
    useAuthStore.getState().clearSession();

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <LoginPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("Email"), "user@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(
      () => {
        expect(useAuthStore.getState().session?.user.email).toBe("user@voiceforge.ai");
      },
      { timeout: 10000 },
    );
  });
});
