import { act, renderHook } from "@testing-library/react";
import toast from "react-hot-toast";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { previewVoiceProfile } from "@/services/api/voice-profiles";
import { useTextToSpeech } from "@/services/audio/tts";
import { usePreferencesStore } from "@/store/preferences-store";

vi.mock("react-hot-toast", () => ({
  default: {
    error: vi.fn(),
  },
}));

vi.mock("@/services/api/voice-profiles", () => ({
  previewVoiceProfile: vi.fn(),
}));

class MockSpeechSynthesisUtterance {
  readonly text: string;
  rate = 1;
  pitch = 1;
  voice: SpeechSynthesisVoice | null = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(text: string) {
    this.text = text;
  }
}

interface MockAudioInstance {
  currentTime: number;
  play: ReturnType<typeof vi.fn>;
  pause: ReturnType<typeof vi.fn>;
  onended: (() => void) | null;
  onerror: (() => void) | null;
}

const audioInstances: MockAudioInstance[] = [];

class MockAudio {
  currentTime = 0;
  play = vi.fn().mockResolvedValue(undefined);
  pause = vi.fn();
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(_src: string) {
    audioInstances.push(this);
  }
}

const speechSynthesisMock = {
  speak: vi.fn((utterance: MockSpeechSynthesisUtterance) => {
    utterance.onstart?.();
  }),
  cancel: vi.fn(),
  pause: vi.fn(),
  resume: vi.fn(),
  getVoices: vi.fn(() => [] as SpeechSynthesisVoice[]),
};

const createObjectUrlMock = vi.fn(() => "blob:voiceforge-test");
const revokeObjectUrlMock = vi.fn();

function resetVoicePreferences(): void {
  usePreferencesStore.setState((state) => ({
    ...state,
    voice: {
      voiceName: "",
      voiceProfileId: undefined,
      speechRate: 1,
      speechPitch: 1,
      autoPlayResponses: false,
    },
  }));
}

describe("useTextToSpeech", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    audioInstances.length = 0;
    resetVoicePreferences();
    vi.stubGlobal("SpeechSynthesisUtterance", MockSpeechSynthesisUtterance);
    vi.stubGlobal("Audio", MockAudio);
    Object.defineProperty(window, "speechSynthesis", {
      configurable: true,
      value: speechSynthesisMock,
    });
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      writable: true,
      value: createObjectUrlMock,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      writable: true,
      value: revokeObjectUrlMock,
    });
    vi.stubGlobal("atob", vi.fn(() => "\u0001\u0002\u0003"));
    vi.spyOn(console, "error").mockImplementation(() => undefined);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    resetVoicePreferences();
  });

  it("uses browser speech synthesis when no voice profile is configured", async () => {
    const browserVoice = { name: "Narrator" } as SpeechSynthesisVoice;
    speechSynthesisMock.getVoices.mockReturnValue([browserVoice]);
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceName: "Narrator",
        speechRate: 1.2,
        speechPitch: 0.8,
      },
    }));

    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Read this");
    });

    expect(speechSynthesisMock.speak).toHaveBeenCalledTimes(1);
    const utterance = speechSynthesisMock.speak.mock.calls[0][0] as MockSpeechSynthesisUtterance;
    expect(utterance.text).toBe("Read this");
    expect(utterance.rate).toBe(1.2);
    expect(utterance.pitch).toBe(0.8);
    expect(utterance.voice).toBe(browserVoice);
    expect(result.current.isPlaying).toBe(true);

    act(() => {
      utterance.onend?.();
    });
    expect(result.current.isPlaying).toBe(false);
  });

  it("pauses and resumes browser speech when no backend audio element is active", async () => {
    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Browser controls");
    });
    expect(result.current.isPlaying).toBe(true);

    act(() => {
      result.current.pause();
    });
    expect(speechSynthesisMock.pause).toHaveBeenCalledTimes(1);
    expect(result.current.isPlaying).toBe(false);

    act(() => {
      result.current.resume();
    });
    expect(speechSynthesisMock.resume).toHaveBeenCalledTimes(1);
    expect(result.current.isPlaying).toBe(true);
  });

  it("plays backend preview audio when a voice profile is configured", async () => {
    vi.mocked(previewVoiceProfile).mockResolvedValue({
      ok: true,
      profile_id: "profile-1",
      preview_text: "Hello",
      audio_b64: "AQID",
    });
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-1",
      },
    }));

    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Hello");
    });

    expect(previewVoiceProfile).toHaveBeenCalledWith("profile-1", "Hello");
    expect(createObjectUrlMock).toHaveBeenCalledTimes(1);
    expect(audioInstances).toHaveLength(1);
    expect(result.current.isPlaying).toBe(true);

    act(() => {
      result.current.pause();
    });
    expect(audioInstances[0].pause).toHaveBeenCalledTimes(1);
    expect(result.current.isPlaying).toBe(false);

    await act(async () => {
      result.current.resume();
    });
    expect(audioInstances[0].play).toHaveBeenCalledTimes(2);
    expect(result.current.isPlaying).toBe(true);

    act(() => {
      audioInstances[0].onended?.();
    });
    expect(revokeObjectUrlMock).toHaveBeenCalledWith("blob:voiceforge-test");
    expect(result.current.isPlaying).toBe(false);
  });

  it("falls back to browser speech when backend preview fails", async () => {
    vi.mocked(previewVoiceProfile).mockRejectedValue(new Error("backend unavailable"));
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-2",
      },
    }));

    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Fallback path");
    });

    expect(previewVoiceProfile).toHaveBeenCalledWith("profile-2", "Fallback path");
    expect(speechSynthesisMock.speak).toHaveBeenCalledTimes(1);
  });

  it("falls back to browser speech when backend preview returns non-playable payload", async () => {
    vi.mocked(previewVoiceProfile).mockResolvedValue({
      ok: false,
      profile_id: "profile-2",
      preview_text: "No audio",
      audio_b64: "",
    });
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-2",
      },
    }));

    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Fallback from payload");
    });

    expect(previewVoiceProfile).toHaveBeenCalledWith("profile-2", "Fallback from payload");
    expect(speechSynthesisMock.speak).toHaveBeenCalledTimes(1);
  });

  it("uses browser fallback when preferred voice name is not available", async () => {
    speechSynthesisMock.getVoices.mockReturnValue([{ name: "Narrator" } as SpeechSynthesisVoice]);
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceName: "Unknown Voice",
      },
    }));

    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("No match voice");
    });

    const utterance = speechSynthesisMock.speak.mock.calls[0][0] as MockSpeechSynthesisUtterance;
    expect(utterance.voice).toBeNull();
  });

  it("stops current playback and resets state", async () => {
    vi.mocked(previewVoiceProfile).mockResolvedValue({
      ok: true,
      profile_id: "profile-3",
      preview_text: "Stop this",
      audio_b64: "AQID",
    });
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-3",
      },
    }));
    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Stop this");
    });

    act(() => {
      result.current.stop();
    });

    expect(speechSynthesisMock.cancel).toHaveBeenCalledTimes(2);
    expect(audioInstances[0].pause).toHaveBeenCalled();
    expect(audioInstances[0].currentTime).toBe(0);
    expect(result.current.isPlaying).toBe(false);
  });

  it("does nothing for blank text input", async () => {
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-blank",
      },
    }));
    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("   ");
    });

    expect(previewVoiceProfile).not.toHaveBeenCalled();
    expect(speechSynthesisMock.speak).not.toHaveBeenCalled();
    expect(result.current.isPlaying).toBe(false);
  });

  it("shows toast when backend audio playback fails", async () => {
    vi.mocked(previewVoiceProfile).mockResolvedValue({
      ok: true,
      profile_id: "profile-4",
      preview_text: "Error",
      audio_b64: "AQID",
    });
    usePreferencesStore.setState((state) => ({
      ...state,
      voice: {
        ...state.voice,
        voiceProfileId: "profile-4",
      },
    }));
    const { result } = renderHook(() => useTextToSpeech());

    await act(async () => {
      await result.current.play("Error");
    });

    act(() => {
      audioInstances[0].onerror?.();
    });

    expect(toast.error).toHaveBeenCalledWith("Audio playback failed");
    expect(result.current.isPlaying).toBe(false);
  });
});
