import { describe, expect, it } from "vitest";

import { sanitizeText } from "@/lib/sanitize";

describe("sanitizeText", () => {
  it("removes script tags", () => {
    const value = sanitizeText('<script>alert(1)</script>Hello');
    expect(value).toBe("Hello");
  });

  it("trims whitespace", () => {
    expect(sanitizeText("   hello  ")).toBe("hello");
  });
});
