import { del, get, set } from "idb-keyval";
import { afterEach, describe, expect, it, vi } from "vitest";

import { deleteAudioBlob, getAudioBlob, storeAudioBlob } from "@/services/audio/indexeddb";

vi.mock("idb-keyval", () => ({
  get: vi.fn(),
  set: vi.fn(),
  del: vi.fn(),
}));

describe("indexeddb audio helpers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.clearAllMocks();
  });

  it("stores blob and returns generated key", async () => {
    const randomUuidSpy = vi
      .spyOn(crypto, "randomUUID")
      .mockReturnValue("123e4567-e89b-12d3-a456-426614174000");
    const blob = new Blob(["abc"], { type: "audio/wav" });

    const key = await storeAudioBlob(blob);

    expect(randomUuidSpy).toHaveBeenCalledTimes(1);
    expect(set).toHaveBeenCalledWith("audio-123e4567-e89b-12d3-a456-426614174000", blob);
    expect(key).toBe("audio-123e4567-e89b-12d3-a456-426614174000");
  });

  it("loads existing blob by key", async () => {
    const blob = new Blob(["abc"], { type: "audio/mpeg" });
    vi.mocked(get).mockResolvedValue(blob);

    const value = await getAudioBlob("audio-1");

    expect(get).toHaveBeenCalledWith("audio-1");
    expect(value).toBe(blob);
  });

  it("returns null when blob is not found", async () => {
    vi.mocked(get).mockResolvedValue(undefined);

    const value = await getAudioBlob("missing-audio");

    expect(value).toBeNull();
  });

  it("deletes blob by key", async () => {
    await deleteAudioBlob("audio-2");

    expect(del).toHaveBeenCalledWith("audio-2");
  });
});
