const SECRET = "voiceforge-web-local-v1";

function xorTransform(value: string): string {
  return value
    .split("")
    .map((char, index) => {
      const xorCode = char.charCodeAt(0) ^ SECRET.charCodeAt(index % SECRET.length);
      return String.fromCharCode(xorCode);
    })
    .join("");
}

function encrypt(value: string): string {
  return btoa(xorTransform(value));
}

function decrypt(value: string): string {
  return xorTransform(atob(value));
}

export function createEncryptedStorage(namespace: string): Storage {
  return {
    get length() {
      return window.localStorage.length;
    },
    clear() {
      window.localStorage.clear();
    },
    key(index: number) {
      return window.localStorage.key(index);
    },
    getItem(key: string) {
      const raw = window.localStorage.getItem(`${namespace}:${key}`);
      if (!raw) return null;
      try {
        return decrypt(raw);
      } catch {
        return null;
      }
    },
    setItem(key: string, value: string) {
      window.localStorage.setItem(`${namespace}:${key}`, encrypt(value));
    },
    removeItem(key: string) {
      window.localStorage.removeItem(`${namespace}:${key}`);
    },
  };
}
