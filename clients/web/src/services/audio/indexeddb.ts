import { del, get, set } from "idb-keyval";

export async function storeAudioBlob(blob: Blob): Promise<string> {
  const key = `audio-${crypto.randomUUID()}`;
  await set(key, blob);
  return key;
}

export async function getAudioBlob(key: string): Promise<Blob | null> {
  const value = await get<Blob>(key);
  return value ?? null;
}

export async function deleteAudioBlob(key: string): Promise<void> {
  await del(key);
}
