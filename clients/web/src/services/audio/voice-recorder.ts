import { useCallback, useRef, useState } from "react";

import { storeAudioBlob } from "@/services/audio/indexeddb";

interface VoiceRecordingResult {
  transcript: string;
  blobKey?: string;
}

interface VoiceRecorderState {
  isRecording: boolean;
  hasPermission: boolean;
  waveform: number[];
  interimTranscript: string;
  error: string;
  recordingDuration: number;
  startRecording: () => Promise<void>;
  stopRecording: () => Promise<VoiceRecordingResult>;
}

type SpeechRecognitionCtor = new () => {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

export function useVoiceRecorder(): VoiceRecorderState {
  const [isRecording, setIsRecording] = useState(false);
  const [hasPermission, setHasPermission] = useState(false);
  const [waveform, setWaveform] = useState<number[]>(new Array(32).fill(0));
  const [interimTranscript, setInterimTranscript] = useState("");
  const [error, setError] = useState("");
  const [recordingDuration, setRecordingDuration] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const transcriptRef = useRef("");
  const animationFrameRef = useRef<number | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const recognitionRef = useRef<InstanceType<SpeechRecognitionCtor> | null>(null);
  const durationIntervalRef = useRef<number | null>(null);
  const recordingStartTimeRef = useRef<number>(0);

  const startWaveform = useCallback(() => {
    const analyser = analyserRef.current;
    if (!analyser) return;
    const bucket = new Uint8Array(analyser.frequencyBinCount);

    const loop = () => {
      analyser.getByteFrequencyData(bucket);
      const width = 32;
      const bins = new Array(width).fill(0).map((_, index) => {
        const start = Math.floor((bucket.length / width) * index);
        const end = Math.floor((bucket.length / width) * (index + 1));
        let sum = 0;
        for (let pointer = start; pointer < end; pointer += 1) {
          sum += bucket[pointer];
        }
        const average = sum / Math.max(1, end - start);
        return Math.min(1, average / 180);
      });
      setWaveform(bins);
      animationFrameRef.current = window.requestAnimationFrame(loop);
    };

    animationFrameRef.current = window.requestAnimationFrame(loop);
  }, []);

  const stopWaveform = useCallback(() => {
    if (animationFrameRef.current !== null) {
      window.cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    setWaveform(new Array(32).fill(0));
  }, []);

  const startRecording = useCallback(async () => {
    if (isRecording) return;

    setError("");
    transcriptRef.current = "";
    setInterimTranscript("");
    audioChunksRef.current = [];
    setRecordingDuration(0);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      setHasPermission(true);

      const audioContext = new AudioContext();
      audioContextRef.current = audioContext;
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 2048;
      source.connect(analyser);
      analyserRef.current = analyser;
      startWaveform();

      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      mediaRecorder.ondataavailable = (event: BlobEvent) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };
      mediaRecorder.start();

      recordingStartTimeRef.current = Date.now();
      durationIntervalRef.current = window.setInterval(() => {
        const elapsed = Math.floor((Date.now() - recordingStartTimeRef.current) / 1000);
        setRecordingDuration(elapsed);
      }, 1000);

      setIsRecording(true);
    } catch {
      setError("Microphone permission denied or unavailable.");
      setHasPermission(false);
      setInterimTranscript("");
      stopWaveform();
    }
  }, [isRecording, startWaveform, stopWaveform]);

  const stopRecording = useCallback(async (): Promise<VoiceRecordingResult> => {
    if (!isRecording) return { transcript: transcriptRef.current };

    const finalTranscript = transcriptRef.current.trim();
    setIsRecording(false);

    if (durationIntervalRef.current) {
      clearInterval(durationIntervalRef.current);
      durationIntervalRef.current = null;
    }

    recognitionRef.current?.stop();
    recognitionRef.current = null;
    setInterimTranscript("");

    const stream = mediaStreamRef.current;
    stream?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;

    stopWaveform();

    if (audioContextRef.current) {
      await audioContextRef.current.close();
      audioContextRef.current = null;
    }

    const mediaRecorder = mediaRecorderRef.current;
    if (!mediaRecorder) {
      return { transcript: finalTranscript };
    }

    const blob = await new Promise<Blob>((resolve) => {
      mediaRecorder.onstop = () => {
        resolve(new Blob(audioChunksRef.current, { type: "audio/webm" }));
      };
      mediaRecorder.stop();
    });

    mediaRecorderRef.current = null;
    const blobKey = blob.size > 0 ? await storeAudioBlob(blob) : undefined;

    return {
      transcript: finalTranscript,
      blobKey,
    };
  }, [isRecording, stopWaveform]);

  return {
    isRecording,
    hasPermission,
    waveform,
    interimTranscript,
    error,
    recordingDuration,
    startRecording,
    stopRecording,
  };
}
