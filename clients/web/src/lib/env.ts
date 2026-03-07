const DEFAULT_API_BASE_URL = "http://localhost:8000";

export const env = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL,
  requireAuth: (import.meta.env.VITE_REQUIRE_AUTH ?? "true").toLowerCase() !== "false",
  apiKey: import.meta.env.VITE_API_KEY,
  apiKeyId: import.meta.env.VITE_API_KEY_ID,
  orgId: import.meta.env.VITE_ORG_ID,
};
