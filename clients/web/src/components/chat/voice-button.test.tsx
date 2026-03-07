import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { VoiceButton } from "@/components/chat/voice-button";
import { useVoiceRecorder } from "@/services/audio/voice-recorder";

vi.mock("@/services/audio/voice-recorder", () => ({
  useVoiceRecorder: vi.fn(),
}));

function createRecorderState(overrides?: Partial<ReturnType<typeof useVoiceRecorder>>) {
  return {
    isRecording: false,
    hasPermission: true,
    waveform: new Array(32).fill(0.5),
    interimTranscript: "",
    error: "",
    recordingDuration: 0,
    startRecording: vi.fn(async () => undefined),
    stopRecording: vi.fn(async () => ({ transcript: "Hello", blobKey: "audio-1" })),
    ...overrides,
  };
}

describe("VoiceButton", () => {
  beforeEach(() => {
    Object.defineProperty(HTMLElement.prototype, "setPointerCapture", {
      configurable: true,
      value: vi.fn(),
    });
    Object.defineProperty(HTMLElement.prototype, "hasPointerCapture", {
      configurable: true,
      value: vi.fn(() => true),
    });
    Object.defineProperty(HTMLElement.prototype, "releasePointerCapture", {
      configurable: true,
      value: vi.fn(),
    });
  });

  afterEach(() => {
    cleanup();
  });

  it("starts and stops recording on pointer interactions and submits transcript", async () => {
    const recorder = createRecorderState({
      isRecording: true,
      recordingDuration: 2, // Set duration >= 1 to enable send
      stopRecording: vi.fn(async () => ({ transcript: "Voice input", blobKey: "audio-9" })),
    });
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);
    const onVoiceSubmit = vi.fn();

    render(<VoiceButton disabled={false} onVoiceSubmit={onVoiceSubmit} />);
    const button = screen.getByRole("button", { name: "Stop recording and send" });

    fireEvent.pointerDown(button, { pointerId: 1 });
    fireEvent.pointerUp(button, { pointerId: 1 });

    await waitFor(() => {
      expect(recorder.startRecording).toHaveBeenCalledTimes(1);
      expect(recorder.stopRecording).toHaveBeenCalledTimes(1);
      expect(onVoiceSubmit).toHaveBeenCalledWith({ transcript: "Voice input", blobKey: "audio-9" });
    });
  });

  it("does not submit when transcript is empty after stop", async () => {
    const recorder = createRecorderState({
      isRecording: true,
      stopRecording: vi.fn(async () => ({ transcript: "   " })),
    });
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);
    const onVoiceSubmit = vi.fn();

    render(<VoiceButton disabled={false} onVoiceSubmit={onVoiceSubmit} />);
    const button = screen.getByRole("button", { name: "Stop recording and send" });

    fireEvent.pointerDown(button, { pointerId: 7 });
    fireEvent.pointerUp(button, { pointerId: 7 });

    expect(onVoiceSubmit).not.toHaveBeenCalled();
  });

  it("does nothing when disabled", () => {
    const recorder = createRecorderState();
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);
    const onVoiceSubmit = vi.fn();

    render(<VoiceButton disabled onVoiceSubmit={onVoiceSubmit} />);
    const button = screen.getByRole("button", { name: "Hold to record voice" });

    fireEvent.pointerDown(button, { pointerId: 2 });
    fireEvent.pointerUp(button, { pointerId: 2 });

    expect(recorder.startRecording).not.toHaveBeenCalled();
    expect(recorder.stopRecording).not.toHaveBeenCalled();
  });

  it("renders listening and interim transcript states", () => {
    const recorder = createRecorderState({
      isRecording: true,
      recordingDuration: 2, // Set duration >= 1 to show transcript
      interimTranscript: "   hello interim   ",
    });
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);

    const { rerender } = render(<VoiceButton disabled={false} onVoiceSubmit={vi.fn()} />);
    expect(screen.getByText("hello interim")).toBeInTheDocument();

    vi.mocked(useVoiceRecorder).mockReturnValue(
      createRecorderState({
        isRecording: true,
        recordingDuration: 2,
        interimTranscript: "   ",
      }),
    );
    rerender(<VoiceButton disabled={false} onVoiceSubmit={vi.fn()} />);
    expect(screen.getByText("Listening...")).toBeInTheDocument();
  });

  it("shows recorder errors and waveform bars", () => {
    const recorder = createRecorderState({
      waveform: [0, 0.2, 1],
      error: "microphone error",
    });
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);

    render(<VoiceButton disabled={false} onVoiceSubmit={vi.fn()} />);

    const bars = screen.getByLabelText("Recording waveform").querySelectorAll("span");
    expect(bars).toHaveLength(3);
    expect(screen.getByText("microphone error")).toBeInTheDocument();
  });

  it("stops recording on pointer cancel", async () => {
    const recorder = createRecorderState({
      isRecording: true,
      recordingDuration: 2, // Set duration >= 1 to enable send
      stopRecording: vi.fn(async () => ({ transcript: "Cancelled", blobKey: "audio-cancel" })),
    });
    vi.mocked(useVoiceRecorder).mockReturnValue(recorder);
    const onVoiceSubmit = vi.fn();

    render(<VoiceButton disabled={false} onVoiceSubmit={onVoiceSubmit} />);
    const button = screen.getByRole("button", { name: "Stop recording and send" });

    fireEvent.pointerCancel(button);

    await waitFor(() => {
      expect(recorder.stopRecording).toHaveBeenCalledTimes(1);
      expect(onVoiceSubmit).toHaveBeenCalledWith({ transcript: "Cancelled", blobKey: "audio-cancel" });
    });
  });
});
