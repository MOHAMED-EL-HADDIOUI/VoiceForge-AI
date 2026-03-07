export const AUTH_EXPIRED_EVENT = "voiceforge-auth-expired";

export function dispatchAuthExpiredEvent(): void {
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}
