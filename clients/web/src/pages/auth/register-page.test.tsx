import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import RegisterPage from "@/pages/auth/register-page";
import { useAuthStore } from "@/store/auth-store";

describe("RegisterPage", () => {
  it("registers and authenticates user", async () => {
    const user = userEvent.setup();
    useAuthStore.getState().clearSession();

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <RegisterPage />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("Email"), "new@voiceforge.ai");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Confirm password"), "password123");
    await user.click(screen.getByRole("button", { name: "Register" }));

    await waitFor(
      () => {
        expect(useAuthStore.getState().session?.user.email).toBe("new@voiceforge.ai");
        expect(useAuthStore.getState().session?.accessToken).toBe("token-register");
      },
      { timeout: 10000 },
    );
  });
});
