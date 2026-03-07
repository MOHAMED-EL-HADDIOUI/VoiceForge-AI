export const apiBaseUrl = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8080";
export const apiKey = process.env.EXPO_PUBLIC_API_KEY?.trim() || undefined;
export const apiKeyId = process.env.EXPO_PUBLIC_API_KEY_ID?.trim() || undefined;
export const orgId = process.env.EXPO_PUBLIC_ORG_ID?.trim() || undefined;
