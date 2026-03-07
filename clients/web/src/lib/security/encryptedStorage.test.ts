import { afterEach, describe, expect, it } from "vitest";

import { createEncryptedStorage } from "@/lib/security/encryptedStorage";

describe("createEncryptedStorage", () => {
  afterEach(() => {
    window.localStorage.clear();
  });

  it("stores encrypted values with namespace prefix and decrypts on read", () => {
    const storage = createEncryptedStorage("secure");

    storage.setItem("token", "secret-value");

    const raw = window.localStorage.getItem("secure:token");
    expect(raw).toBeTruthy();
    expect(raw).not.toBe("secret-value");
    expect(storage.getItem("token")).toBe("secret-value");
  });

  it("returns null for missing keys and corrupt payloads", () => {
    const storage = createEncryptedStorage("secure");

    expect(storage.getItem("missing")).toBeNull();
    window.localStorage.setItem("secure:bad", "%%%not-base64%%%");
    expect(storage.getItem("bad")).toBeNull();
  });

  it("proxies key, length, removeItem, and clear to localStorage", () => {
    const storage = createEncryptedStorage("secure");

    storage.setItem("a", "one");
    storage.setItem("b", "two");
    expect(storage.length).toBe(window.localStorage.length);
    expect(storage.key(0)).toBe(window.localStorage.key(0));

    storage.removeItem("a");
    expect(window.localStorage.getItem("secure:a")).toBeNull();
    expect(storage.getItem("a")).toBeNull();

    storage.clear();
    expect(window.localStorage.length).toBe(0);
  });
});
