import { describe, expect, it } from "vitest";

import { getErrorDetail, getErrorStatus } from "@/lib/api-error";

describe("getErrorStatus", () => {
  it("returns undefined for non-error inputs", () => {
    expect(getErrorStatus(null)).toBeUndefined();
    expect(getErrorStatus("boom")).toBeUndefined();
    expect(getErrorStatus(123)).toBeUndefined();
    expect(getErrorStatus({})).toBeUndefined();
  });

  it("returns status when response.status is numeric", () => {
    expect(getErrorStatus({ response: { status: 429 } })).toBe(429);
  });

  it("returns undefined when response.status is missing or invalid", () => {
    expect(getErrorStatus({ response: {} })).toBeUndefined();
    expect(getErrorStatus({ response: { status: "401" } })).toBeUndefined();
  });
});

describe("getErrorDetail", () => {
  it("returns undefined for non-error inputs", () => {
    expect(getErrorDetail(null)).toBeUndefined();
    expect(getErrorDetail("boom")).toBeUndefined();
    expect(getErrorDetail({})).toBeUndefined();
  });

  it("returns a trimmed string payload detail when payload is a string", () => {
    expect(getErrorDetail({ response: { data: "Invalid credentials" } })).toBe("Invalid credentials");
    expect(getErrorDetail({ response: { data: "   " } })).toBeUndefined();
  });

  it("prefers detail over message in object payload", () => {
    expect(
      getErrorDetail({
        response: {
          data: { detail: "Too many requests", message: "fallback" },
        },
      }),
    ).toBe("Too many requests");
  });

  it("falls back to message when detail is missing or empty", () => {
    expect(getErrorDetail({ response: { data: { message: "Bad request" } } })).toBe("Bad request");
    expect(getErrorDetail({ response: { data: { detail: " ", message: "Retry later" } } })).toBe("Retry later");
  });

  it("returns undefined when object payload lacks detail/message", () => {
    expect(getErrorDetail({ response: { data: { reason: "ignored" } } })).toBeUndefined();
    expect(getErrorDetail({ response: { data: { detail: 100 } } })).toBeUndefined();
  });
});
