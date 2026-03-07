import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Button } from "@/components/ui/button";

describe("Button", () => {
  it("renders a native button by default", () => {
    render(<Button>Submit</Button>);

    const button = screen.getByRole("button", { name: "Submit" });
    expect(button.tagName).toBe("BUTTON");
    expect(button.className).toContain("bg-brand");
  });

  it("renders child element when asChild is enabled", () => {
    render(
      <Button asChild variant="ghost" size="sm">
        <a href="/docs">Docs</a>
      </Button>,
    );

    const link = screen.getByRole("link", { name: "Docs" });
    expect(link.tagName).toBe("A");
    expect(link.className).toContain("bg-transparent");
    expect(link.className).toContain("h-8");
  });
});
