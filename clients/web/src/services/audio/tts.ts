import { useMemo, useRef, useState, useCallback } from "react";
import toast from "react-hot-toast";

import { usePreferencesStore } from "@/store/preferences-store";
import { previewVoiceProfile } from "@/services/api/voice-profiles";

interface TtsControls {
  isPlaying: boolean;
  play: (text: string) => void;
  pause: () => void;
  resume: () => void;
  stop: () => void;
}

export function useTextToSpeech(): TtsControls {
  // Native Browser TTS
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  // Backend TTS (Audio Element)
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const voicePreferences = usePreferencesStore((state) => state.voice);

  const selectedBrowserVoice = useMemo(() => {
    if (!voicePreferences.voiceName) return null;
    // Only search browser voices if we don't have a profile ID, OR if voiceName doesn't match a backend profile
    // But typically voiceProfileId takes precedence.
    return window.speechSynthesis.getVoices().find((voice) => voice.name === voicePreferences.voiceName) ?? null;
  }, [voicePreferences.voiceName]);

  const stop = useCallback(() => {
    // Stop Browser TTS
    window.speechSynthesis.cancel();
    utteranceRef.current = null;

    // Stop Backend TTS
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }

    setIsPlaying(false);
  }, []);

  const play = useCallback(async (text: string) => {
    if (!text.trim()) return;

    // Stop any current playback
    stop();

    const { voiceProfileId } = voicePreferences;

    // 1. Try Backend VoiceForge TTS if Profile ID is set
    if (voiceProfileId) {
      try {
        setIsPlaying(true); // Optimistic state
        const result = await previewVoiceProfile(voiceProfileId, text);

        if (result.ok && result.audio_b64) {
          const binaryString = window.atob(result.audio_b64);
          const bytes = new Uint8Array(binaryString.length);
          for (let i = 0; i < binaryString.length; i++) {
            bytes[i] = binaryString.charCodeAt(i);
          }
          const blob = new Blob([bytes], { type: "audio/wav" });
          const url = URL.createObjectURL(blob);

          const audio = new Audio(url);
          audioRef.current = audio;

          audio.onended = () => {
            setIsPlaying(false);
            URL.revokeObjectURL(url);
            audioRef.current = null;
          };

          audio.onerror = () => {
            console.error("Audio playback error");
            setIsPlaying(false);
            toast.error("Audio playback failed");
          };

          await audio.play();
          return;
        }
      } catch (error) {
        console.error("Backend TTS failed, falling back to browser:", error);
        // Fallback to browser will happen below
        setIsPlaying(false);
      }
    }

    // 2. Fallback to Browser SpeechSynthesis
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = voicePreferences.speechRate;
    utterance.pitch = voicePreferences.speechPitch;
    if (selectedBrowserVoice) utterance.voice = selectedBrowserVoice;

    utterance.onstart = () => setIsPlaying(true);
    utterance.onend = () => setIsPlaying(false);
    utterance.onerror = () => setIsPlaying(false);

    utteranceRef.current = utterance;
    window.speechSynthesis.speak(utterance);
  }, [voicePreferences, selectedBrowserVoice, stop]);

  const pause = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      setIsPlaying(false);
    } else {
      window.speechSynthesis.pause();
      setIsPlaying(false);
    }
  }, []);

  const resume = useCallback(() => {
    if (audioRef.current) {
      void audioRef.current.play();
      setIsPlaying(true);
    } else {
      window.speechSynthesis.resume();
      setIsPlaying(true);
    }
  }, []);

  return { isPlaying, play, pause, resume, stop };
}
