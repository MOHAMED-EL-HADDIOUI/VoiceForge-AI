import type { TokenSnapshot, TokenStorage } from "./types";

class MemoryTokenStorage implements TokenStorage {
  private tokens: TokenSnapshot | null = null;

  get(): TokenSnapshot | null {
    return this.tokens;
  }

  set(tokens: TokenSnapshot): void {
    this.tokens = tokens;
  }

  clear(): void {
    this.tokens = null;
  }
}

class BrowserTokenStorage implements TokenStorage {
  private readonly key = "voiceforge.sdk.tokens";

  get(): TokenSnapshot | null {
    const raw = globalThis.localStorage?.getItem(this.key);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw) as TokenSnapshot;
    } catch {
      return null;
    }
  }

  set(tokens: TokenSnapshot): void {
    globalThis.localStorage?.setItem(this.key, JSON.stringify(tokens));
  }

  clear(): void {
    globalThis.localStorage?.removeItem(this.key);
  }
}

export function createDefaultTokenStorage(): TokenStorage {
  if (typeof window !== "undefined" && typeof window.localStorage !== "undefined") {
    return new BrowserTokenStorage();
  }
  return new MemoryTokenStorage();
}
