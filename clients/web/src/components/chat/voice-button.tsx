import { Mic, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useVoiceRecorder } from "@/services/audio/voice-recorder";

interface VoiceButtonProps {
  disabled: boolean;
  onVoiceSubmit: (payload: { transcript: string; blobKey?: string }) => void;
}

export function VoiceButton({ disabled, onVoiceSubmit }: VoiceButtonProps): JSX.Element {
  const recorder = useVoiceRecorder();
  const transcriptPreview = recorder.interimTranscript.trim();
  const canSend = recorder.recordingDuration >= 1;

  const formatDuration = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const start = async () => {
    if (disabled) return;
    await recorder.startRecording();
  };

  const stop = async () => {
    if (!recorder.isRecording) return;
    if (!canSend) {
      await recorder.stopRecording();
      return;
    }
    const result = await recorder.stopRecording();
    if (result.transcript.trim()) {
      onVoiceSubmit(result);
    }
  };

  const cancel = async () => {
    if (!recorder.isRecording) return;
    await recorder.stopRecording();
  };

  return (
    <div className="min-w-[11rem]">
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant={recorder.isRecording ? "destructive" : "secondary"}
          className="h-10 w-10 rounded-full p-0"
          aria-label={recorder.isRecording ? "Stop recording and send" : "Hold to record voice"}
          onPointerDown={(event) => {
            event.currentTarget.setPointerCapture(event.pointerId);
            void start();
          }}
          onPointerUp={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) {
              event.currentTarget.releasePointerCapture(event.pointerId);
            }
            void stop();
          }}
          onPointerCancel={() => {
            void stop();
          }}
          disabled={disabled}
        >
          <Mic className={`h-4 w-4 ${recorder.isRecording ? "animate-pulse" : ""}`} />
        </Button>
        
        {recorder.isRecording && (
          <>
            <div className="flex h-8 flex-1 items-center gap-1" aria-live="polite">
              <span className="font-mono text-sm text-red-500 dark:text-red-400">
                {formatDuration(recorder.recordingDuration)}
              </span>
              <div className="flex h-4 items-end gap-0.5" aria-label="Recording waveform">
                {recorder.waveform.slice(0, 16).map((value, index) => (
                  <span
                    key={`${index}-${value.toFixed(2)}`}
                    className="w-1 rounded-full bg-brand"
                    style={{
                      height: `${Math.max(4, Math.round(value * 16))}px`,
                      opacity: 1,
                    }}
                  />
                ))}
              </div>
            </div>
            
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-8 w-8 rounded-full p-0"
              onClick={() => void cancel()}
              aria-label="Cancel recording"
            >
              <X className="h-4 w-4" />
            </Button>
          </>
        )}

        {!recorder.isRecording && (
          <div className="flex h-8 flex-1 items-end gap-0.5" aria-live="polite" aria-label="Recording waveform">
            {recorder.waveform.map((value, index) => (
              <span
                key={`${index}-${value.toFixed(2)}`}
                className="w-1 rounded-full bg-brand"
                style={{
                  height: `${Math.max(4, Math.round(value * 28))}px`,
                  opacity: recorder.isRecording ? 1 : 0.3,
                }}
              />
            ))}
          </div>
        )}
      </div>
      <p className="mt-1 min-h-[1rem] text-xs text-zinc-600 dark:text-zinc-400">
        {recorder.isRecording 
          ? canSend 
            ? (transcriptPreview || "Listening...") 
            : "Recording..." 
          : ""}
      </p>
      {recorder.error ? <p className="text-xs text-rose-600 dark:text-rose-300">{recorder.error}</p> : null}
    </div>
  );
}
