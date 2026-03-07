export function getErrorStatus(error: unknown): number | undefined {
  if (typeof error !== "object" || error === null) return undefined;
  if (!("response" in error)) return undefined;
  const response = (error as { response?: { status?: unknown } }).response;
  if (!response) return undefined;
  return typeof response.status === "number" ? response.status : undefined;
}

export function getErrorDetail(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null) return undefined;
  if (!("response" in error)) return undefined;
  const response = (error as { response?: { data?: unknown } }).response;
  const payload = response?.data;
  if (typeof payload === "string" && payload.trim()) return payload;
  if (typeof payload !== "object" || payload === null) return undefined;
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  const message = (payload as { message?: unknown }).message;
  if (typeof message === "string" && message.trim()) return message;
  return undefined;
}
