import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Pause, Volume2, VolumeX, Download, SkipBack, SkipForward } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";

export interface VoicePlayerProps {
  audioUrl?: string;
  audioBlob?: Blob;
  autoPlay?: boolean;
  showDownload?: boolean;
  className?: string;
  onPlaybackComplete?: () => void;
  onPlaybackStart?: () => void;
  onPlaybackPause?: () => void;
}

export function VoicePlayer({
  audioUrl,
  audioBlob,
  autoPlay = false,
  showDownload = true,
  className,
  onPlaybackComplete,
  onPlaybackStart,
  onPlaybackPause,
}: VoicePlayerProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1);
  const [isMuted, setIsMuted] = useState(false);
  const [playbackRate, setPlaybackRate] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const progressIntervalRef = useRef<NodeJS.Timeout | null>(null);

  // Initialize audio element
  useEffect(() => {
    const audio = new Audio();
    audioRef.current = audio;

    audio.addEventListener("loadedmetadata", () => {
      setDuration(audio.duration);
      setIsLoading(false);
    });

    audio.addEventListener("ended", () => {
      setIsPlaying(false);
      setCurrentTime(0);
      if (onPlaybackComplete) {
        onPlaybackComplete();
      }
    });

    audio.addEventListener("error", () => {
      setError("Failed to load audio");
      setIsLoading(false);
      setIsPlaying(false);
    });

    return () => {
      audio.pause();
      audio.src = "";
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current);
      }
    };
  }, [onPlaybackComplete]);

  // Load audio source
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    setIsLoading(true);
    setError(null);

    if (audioBlob) {
      const url = URL.createObjectURL(audioBlob);
      audio.src = url;

      return () => {
        URL.revokeObjectURL(url);
      };
    } else if (audioUrl) {
      audio.src = audioUrl;
    }
  }, [audioUrl, audioBlob]);

  // Auto-play
  useEffect(() => {
    if (autoPlay && audioRef.current && !isPlaying) {
      playAudio();
    }
  }, [autoPlay]); // eslint-disable-line react-hooks/exhaustive-deps

  // Update progress
  useEffect(() => {
    if (isPlaying) {
      progressIntervalRef.current = setInterval(() => {
        if (audioRef.current) {
          setCurrentTime(audioRef.current.currentTime);
        }
      }, 100);
    } else {
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current);
        progressIntervalRef.current = null;
      }
    }

    return () => {
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current);
      }
    };
  }, [isPlaying]);

  // Play audio
  const playAudio = useCallback(async () => {
    const audio = audioRef.current;
    if (!audio) return;

    try {
      await audio.play();
      setIsPlaying(true);
      if (onPlaybackStart) {
        onPlaybackStart();
      }
    } catch {
      setError("Failed to play audio");
      setIsPlaying(false);
    }
  }, [onPlaybackStart]);

  // Pause audio
  const pauseAudio = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) return;

    audio.pause();
    setIsPlaying(false);
    if (onPlaybackPause) {
      onPlaybackPause();
    }
  }, [onPlaybackPause]);

  // Toggle play/pause
  const togglePlayPause = useCallback(() => {
    if (isPlaying) {
      pauseAudio();
    } else {
      playAudio();
    }
  }, [isPlaying, playAudio, pauseAudio]);

  // Seek to position
  const seekTo = useCallback((time: number) => {
    const audio = audioRef.current;
    if (!audio) return;

    audio.currentTime = time;
    setCurrentTime(time);
  }, []);

  // Handle progress bar change
  const handleProgressChange = useCallback(
    (value: number[]) => {
      seekTo(value[0]);
    },
    [seekTo]
  );

  // Skip forward/backward
  const skip = useCallback(
    (seconds: number) => {
      const audio = audioRef.current;
      if (!audio) return;

      const newTime = Math.max(0, Math.min(duration, currentTime + seconds));
      seekTo(newTime);
    },
    [currentTime, duration, seekTo]
  );

  // Handle volume change
  const handleVolumeChange = useCallback((value: number[]) => {
    const audio = audioRef.current;
    if (!audio) return;

    const newVolume = value[0];
    audio.volume = newVolume;
    setVolume(newVolume);
    setIsMuted(newVolume === 0);
  }, []);

  // Toggle mute
  const toggleMute = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) return;

    if (isMuted) {
      audio.volume = volume || 0.5;
      setIsMuted(false);
    } else {
      audio.volume = 0;
      setIsMuted(true);
    }
  }, [isMuted, volume]);

  // Change playback rate
  const changePlaybackRate = useCallback(() => {
    const audio = audioRef.current;
    if (!audio) return;

    const rates = [0.5, 0.75, 1, 1.25, 1.5, 2];
    const currentIndex = rates.indexOf(playbackRate);
    const nextIndex = (currentIndex + 1) % rates.length;
    const newRate = rates[nextIndex];

    audio.playbackRate = newRate;
    setPlaybackRate(newRate);
  }, [playbackRate]);

  // Download audio
  const downloadAudio = useCallback(() => {
    if (audioBlob) {
      const url = URL.createObjectURL(audioBlob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `recording-${Date.now()}.webm`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } else if (audioUrl) {
      const a = document.createElement("a");
      a.href = audioUrl;
      a.download = `audio-${Date.now()}.mp3`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  }, [audioBlob, audioUrl]);

  // Format time as MM:SS
  const formatTime = (seconds: number): string => {
    if (!isFinite(seconds)) return "00:00";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const hasAudio = audioUrl || audioBlob;

  return (
    <div className={cn("flex flex-col gap-4 p-4 bg-zinc-50 dark:bg-zinc-900 rounded-lg", className)}>
      {/* Progress Bar */}
      <div className="flex items-center gap-3">
        <span className="text-sm font-mono text-zinc-600 dark:text-zinc-400 min-w-[45px]">
          {formatTime(currentTime)}
        </span>
        <Slider
          value={[currentTime]}
          max={duration || 100}
          step={0.1}
          onValueChange={handleProgressChange}
          disabled={!hasAudio || isLoading}
          className="flex-1"
          aria-label="Audio progress"
        />
        <span className="text-sm font-mono text-zinc-600 dark:text-zinc-400 min-w-[45px]">
          {formatTime(duration)}
        </span>
      </div>

      {/* Controls */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          {/* Skip Backward */}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => skip(-10)}
            disabled={!hasAudio || isLoading}
            aria-label="Skip backward 10 seconds"
          >
            <SkipBack className="w-4 h-4" />
          </Button>

          {/* Play/Pause */}
          <Button
            size="lg"
            onClick={togglePlayPause}
            disabled={!hasAudio || isLoading}
            className="rounded-full w-12 h-12"
            aria-label={isPlaying ? "Pause" : "Play"}
          >
            {isPlaying ? <Pause className="w-5 h-5" /> : <Play className="w-5 h-5 ml-0.5" />}
          </Button>

          {/* Skip Forward */}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => skip(10)}
            disabled={!hasAudio || isLoading}
            aria-label="Skip forward 10 seconds"
          >
            <SkipForward className="w-4 h-4" />
          </Button>

          {/* Playback Rate */}
          <Button
            size="sm"
            variant="outline"
            onClick={changePlaybackRate}
            disabled={!hasAudio || isLoading}
            className="min-w-[60px]"
            aria-label={`Playback speed: ${playbackRate}x`}
          >
            {playbackRate}x
          </Button>
        </div>

        <div className="flex items-center gap-2">
          {/* Volume Control */}
          <Button
            size="sm"
            variant="ghost"
            onClick={toggleMute}
            disabled={!hasAudio}
            aria-label={isMuted ? "Unmute" : "Mute"}
          >
            {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
          </Button>

          <Slider
            value={[isMuted ? 0 : volume]}
            max={1}
            step={0.01}
            onValueChange={handleVolumeChange}
            disabled={!hasAudio}
            className="w-24"
            aria-label="Volume"
          />

          {/* Download */}
          {showDownload && (
            <Button
              size="sm"
              variant="ghost"
              onClick={downloadAudio}
              disabled={!hasAudio}
              aria-label="Download audio"
            >
              <Download className="w-4 h-4" />
            </Button>
          )}
        </div>
      </div>

      {/* Loading/Error State */}
      {isLoading && (
        <div className="text-sm text-center text-zinc-600 dark:text-zinc-400">Loading audio...</div>
      )}
      {error && (
        <div className="text-sm text-center text-red-600 dark:text-red-400">{error}</div>
      )}
      {!hasAudio && !isLoading && !error && (
        <div className="text-sm text-center text-zinc-600 dark:text-zinc-400">
          No audio loaded
        </div>
      )}
    </div>
  );
}
