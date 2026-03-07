import { describe, expect, it, vi } from "vitest";

import { AUTH_EXPIRED_EVENT, dispatchAuthExpiredEvent } from "@/lib/auth-events";

describe("auth event helpers", () => {
  it("dispatches auth expired event on window", () => {
    const dispatchSpy = vi.spyOn(window, "dispatchEvent");

    dispatchAuthExpiredEvent();

    expect(dispatchSpy).toHaveBeenCalledWith(expect.any(Event));
    const [event] = dispatchSpy.mock.calls.at(-1) ?? [];
    expect(event).toBeInstanceOf(Event);
    expect((event as Event).type).toBe(AUTH_EXPIRED_EVENT);
  });

  it("notifies listeners for auth expired event", () => {
    const handler = vi.fn();
    window.addEventListener(AUTH_EXPIRED_EVENT, handler);

    dispatchAuthExpiredEvent();

    expect(handler).toHaveBeenCalledTimes(1);
    window.removeEventListener(AUTH_EXPIRED_EVENT, handler);
  });
});
