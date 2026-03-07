import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { storeAudioBlob } from "@/services/audio/indexeddb";
import { useVoiceRecorder } from "@/services/audio/voice-recorder";

vi.mock("@/services/audio/indexeddb", () => ({
  storeAudioBlob: vi.fn(),
}));

const trackStopMock = vi.fn();
const getTracksMock = vi.fn(() => [{ stop: trackStopMock }]);
const mockStream = { getTracks: getTracksMock } as unknown as MediaStream;
const getUserMediaMock = vi.fn<() => Promise<MediaStream>>();

class MockAudioContext {
  static instances: MockAudioContext[] = [];
  close = vi.fn(async () => undefined);
  readonly source = { connect: vi.fn() };
  readonly analyser = {
    fftSize: 0,
    frequencyBinCount: 64,
    getByteFrequencyData: vi.fn((bucket: Uint8Array) => bucket.fill(100)),
  };

  constructor() {
    MockAudioContext.instances.push(this);
  }

  createMediaStreamSource = vi.fn(() => this.source);
  createAnalyser = vi.fn(() => this.analyser);
}

class MockMediaRecorder {
  static instances: MockMediaRecorder[] = [];
  static emitChunk = true;
  ondataavailable: ((event: BlobEvent) => void) | null = null;
  onstop: (() => void) | null = null;

  constructor(_stream: MediaStream) {
    MockMediaRecorder.instances.push(this);
  }

  start = vi.fn(() => {
    if (MockMediaRecorder.emitChunk) {
      this.ondataavailable?.({
        data: new Blob(["voiceforge"], { type: "audio/webm" }),
      } as BlobEvent);
    }
  });

  stop = vi.fn(() => {
    this.onstop?.();
  });
}

class MockSpeechRecognition {
  static instances: MockSpeechRecognition[] = [];
  lang = "";
  continuous = false;
  interimResults = false;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null = null;
  onerror: ((event: { error: string }) => void) | null = null;
  onend: (() => void) | null = null;
  start = vi.fn();
  stop = vi.fn(() => {
    this.onend?.();
  });

  constructor() {
    MockSpeechRecognition.instances.push(this);
  }
}

describe("useVoiceRecorder", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    MockAudioContext.instances = [];
    MockMediaRecorder.instances = [];
    MockSpeechRecognition.instances = [];
    MockMediaRecorder.emitChunk = true;
    trackStopMock.mockClear();
    getTracksMock.mockClear();
    getUserMediaMock.mockReset();

    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: getUserMediaMock,
      },
    });
    vi.stubGlobal("AudioContext", MockAudioContext);
    vi.stubGlobal("MediaRecorder", MockMediaRecorder);
    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      writable: true,
      value: MockSpeechRecognition,
    });
    Object.defineProperty(window, "webkitSpeechRecognition", {
      configurable: true,
      writable: true,
      value: undefined,
    });
    vi.spyOn(window, "requestAnimationFrame").mockImplementation(() => 1);
    vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("records audio and returns transcript + blob key", async () => {
    getUserMediaMock.mockResolvedValue(mockStream);
    vi.mocked(storeAudioBlob).mockResolvedValue("audio-key-1");

    const { result } = renderHook(() => useVoiceRecorder());

    await act(async () => {
      await result.current.startRecording();
    });

    expect(result.current.hasPermission).toBe(true);
    expect(result.current.isRecording).toBe(true);
    expect(MockMediaRecorder.instances).toHaveLength(1);
    // Note: SpeechRecognition is not used in current implementation
    // Transcription happens via backend ASR service

    let recordingResult: Awaited<ReturnType<typeof result.current.stopRecording>> | undefined;
    await act(async () => {
      recordingResult = await result.current.stopRecording();
    });

    // Current implementation returns empty transcript (transcription happens on backend)
    expect(recordingResult).toEqual({
      transcript: "",
      blobKey: "audio-key-1",
    });
    expect(trackStopMock).toHaveBeenCalledTimes(1);
    expect(MockAudioContext.instances[0].close).toHaveBeenCalledTimes(1);
    expect(storeAudioBlob).toHaveBeenCalledTimes(1);
    expect(result.current.isRecording).toBe(false);
    expect(result.current.interimTranscript).toBe("");
  });

  it("updates waveform bins while recording", async () => {
    getUserMediaMock.mockResolvedValue(mockStream);
    vi.mocked(storeAudioBlob).mockResolvedValue("audio-waveform");

    let frameCalls = 0;
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback: FrameRequestCallback) => {
      frameCalls += 1;
      if (frameCalls === 1) {
        callback(0);
      }
      return frameCalls;
    });

    const { result } = renderHook(() => useVoiceRecorder());

    await act(async () => {
      await result.current.startRecording();
    });

    expect(result.current.waveform.some((value) => value > 0)).toBe(true);

    await act(async () => {
      await result.current.stopRecording();
    });
  });

  it("handles denied microphone permissions", async () => {
    getUserMediaMock.mockRejectedValue(new Error("denied"));

    const { result } = renderHook(() => useVoiceRecorder());

    await act(async () => {
      await result.current.startRecording();
    });

    expect(result.current.isRecording).toBe(false);
    expect(result.current.hasPermission).toBe(false);
    expect(result.current.error).toBe("Microphone permission denied or unavailable.");
    expect(result.current.interimTranscript).toBe("");
    expect(result.current.waveform).toEqual(new Array(32).fill(0));
  });

  it("returns transcript directly when stop is called while not recording", async () => {
    const { result } = renderHook(() => useVoiceRecorder());

    let recordingResult: Awaited<ReturnType<typeof result.current.stopRecording>> | undefined;
    await act(async () => {
      recordingResult = await result.current.stopRecording();
    });

    expect(recordingResult).toEqual({ transcript: "" });
  });

  it("supports recording without speech recognition and skips blob persistence for empty audio", async () => {
    Object.defineProperty(window, "SpeechRecognition", {
      configurable: true,
      writable: true,
      value: undefined,
    });
    Object.defineProperty(window, "webkitSpeechRecognition", {
      configurable: true,
      writable: true,
      value: undefined,
    });
    getUserMediaMock.mockResolvedValue(mockStream);
    MockMediaRecorder.emitChunk = false;

    const { result } = renderHook(() => useVoiceRecorder());

    await act(async () => {
      await result.current.startRecording();
    });

    expect(result.current.isRecording).toBe(true);
    expect(result.current.hasPermission).toBe(true);

    let recordingResult: Awaited<ReturnType<typeof result.current.stopRecording>> | undefined;
    await act(async () => {
      recordingResult = await result.current.stopRecording();
    });

    expect(recordingResult).toEqual({ transcript: "", blobKey: undefined });
    expect(storeAudioBlob).not.toHaveBeenCalled();
  });
});
