import { Loader2, Mic2, Play, RefreshCw, Trash2, Upload, Volume2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import toast from "react-hot-toast";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useVoiceCloning } from "@/hooks/useVoiceCloning";

const DEFAULT_SAMPLE_B64 = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=";

export default function VoiceCloningPage(): JSX.Element {
  const {
    voices,
    loading,
    error,
    cloneVoice,
    loadVoices,
    deleteVoice,
    synthesize,
    audioToBase64,
  } = useVoiceCloning();

  const [voiceName, setVoiceName] = useState("");
  const [language, setLanguage] = useState("en");
  const [sampleFile, setSampleFile] = useState<File | null>(null);
  const [sampleBase64, setSampleBase64] = useState("");
  const [selectedVoiceId, setSelectedVoiceId] = useState("");
  const [synthesisText, setSynthesisText] = useState("This is a synthesized sample.");
  const [speed, setSpeed] = useState(1);
  const [pitch, setPitch] = useState(1);
  const [audioUrl, setAudioUrl] = useState("");
  const [isPlaying, setIsPlaying] = useState(false);
  const [isCloning, setIsCloning] = useState(false);
  const [isSynthesizing, setIsSynthesizing] = useState(false);

  const audioRef = useRef<HTMLAudioElement | null>(null);

  const sortedVoices = useMemo(
    () => [...voices].sort((left, right) => right.created_at.localeCompare(left.created_at)),
    [voices],
  );

  useEffect(() => {
    if (!selectedVoiceId && sortedVoices.length > 0) {
      setSelectedVoiceId(sortedVoices[0].voice_id);
    }
  }, [selectedVoiceId, sortedVoices]);

  useEffect(() => {
    if (!audioRef.current) {
      return;
    }
    const onEnded = () => setIsPlaying(false);
    audioRef.current.addEventListener("ended", onEnded);
    return () => {
      audioRef.current?.removeEventListener("ended", onEnded);
    };
  }, []);

  useEffect(
    () => () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    },
    [audioUrl],
  );

  const handleCloneVoice = async (): Promise<void> => {
    if (!voiceName.trim()) {
      toast.error("Voice name is required");
      return;
    }
    if (!sampleFile && !sampleBase64.trim()) {
      toast.error("Upload an audio sample or paste base64");
      return;
    }

    setIsCloning(true);
    try {
      const encodedAudio = sampleBase64.trim() || (sampleFile ? await audioToBase64(sampleFile) : "");
      const created = await cloneVoice({
        display_name: voiceName.trim(),
        audio_base64: encodedAudio,
        language,
      });
      if (!created) {
        toast.error("Voice clone failed");
        return;
      }
      setVoiceName("");
      setSampleFile(null);
      setSampleBase64("");
      setSelectedVoiceId(created.voice_id);
      toast.success("Voice clone created");
    } finally {
      setIsCloning(false);
    }
  };

  const handleSynthesize = async (): Promise<void> => {
    if (!selectedVoiceId) {
      toast.error("Select a cloned voice first");
      return;
    }
    if (!synthesisText.trim()) {
      toast.error("Enter text to synthesize");
      return;
    }

    setIsSynthesizing(true);
    try {
      const audioBlob = await synthesize(selectedVoiceId, {
        text: synthesisText.trim(),
        speed,
        pitch,
      });
      if (!audioBlob) {
        toast.error("Synthesis failed");
        return;
      }

      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
      const nextUrl = URL.createObjectURL(audioBlob);
      setAudioUrl(nextUrl);
      setIsPlaying(true);

      if (!audioRef.current) {
        audioRef.current = new Audio(nextUrl);
      } else {
        audioRef.current.src = nextUrl;
      }
      await audioRef.current.play();
    } finally {
      setIsSynthesizing(false);
    }
  };

  return (
    <div className="flex h-full w-full flex-col overflow-auto bg-zinc-50 dark:bg-zinc-950">
      <div className="border-b border-zinc-200 bg-white px-6 py-8 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto flex w-full max-w-6xl items-start justify-between gap-4">
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.18em] text-zinc-400">Voice Cloning Lab</p>
            <h1 className="mt-2 text-3xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
              Clone, Manage, and Synthesize
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-zinc-600 dark:text-zinc-300">
              Upload a sample, generate a cloned voice, then synthesize speech directly through orchestrator endpoints.
            </p>
          </div>
          <Link to="/voice/my-profiles">
            <Button variant="secondary">Back To Voice Library</Button>
          </Link>
        </div>
      </div>

      <div className="mx-auto grid w-full max-w-6xl gap-6 p-6 lg:grid-cols-5">
        <section className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900 lg:col-span-2">
          <div className="flex items-center gap-2">
            <Mic2 className="h-4 w-4 text-brand" />
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Create Clone</h2>
          </div>

          <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Voice name
            <Input
              className="mt-1"
              value={voiceName}
              onChange={(event) => setVoiceName(event.target.value)}
              placeholder="Example: Support Agent A"
              disabled={isCloning}
            />
          </label>

          <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Language
            <Input
              className="mt-1"
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              placeholder="en"
              disabled={isCloning}
            />
          </label>

          <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Audio sample file
            <Input
              className="mt-1"
              type="file"
              accept="audio/*"
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null;
                setSampleFile(file);
                if (file) {
                  setSampleBase64("");
                }
              }}
              disabled={isCloning}
            />
          </label>

          <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
            Or paste sample base64
            <Textarea
              className="mt-1 min-h-[110px] text-xs font-mono"
              value={sampleBase64}
              onChange={(event) => {
                setSampleBase64(event.target.value.trim());
                if (event.target.value.trim()) {
                  setSampleFile(null);
                }
              }}
              placeholder="audio base64..."
              disabled={isCloning}
            />
          </label>

          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setSampleBase64(DEFAULT_SAMPLE_B64)}
              disabled={isCloning}
            >
              <Upload className="mr-1 h-4 w-4" />
              Use Demo Sample
            </Button>
            <Button
              size="sm"
              onClick={() => {
                void handleCloneVoice();
              }}
              disabled={isCloning || loading}
            >
              {isCloning ? <Loader2 className="mr-1 h-4 w-4 animate-spin" /> : null}
              Clone Voice
            </Button>
          </div>
        </section>

        <section className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900 lg:col-span-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Cloned Voices</h2>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                void loadVoices();
              }}
              disabled={loading}
            >
              <RefreshCw className="mr-1 h-4 w-4" />
              Refresh
            </Button>
          </div>

          {error ? (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
              {error.message}
            </div>
          ) : null}

          <div className="max-h-[180px] space-y-2 overflow-auto pr-1">
            {sortedVoices.length === 0 ? (
              <div className="rounded-lg border border-dashed border-zinc-300 px-3 py-4 text-xs text-zinc-500 dark:border-zinc-700 dark:text-zinc-400">
                No cloned voices yet.
              </div>
            ) : (
              sortedVoices.map((voice) => (
                <div
                  key={voice.voice_id}
                  className={[
                    "flex items-center justify-between rounded-lg border px-3 py-2",
                    selectedVoiceId === voice.voice_id
                      ? "border-brand/50 bg-brand/5"
                      : "border-zinc-200 dark:border-zinc-700",
                  ].join(" ")}
                >
                  <button
                    type="button"
                    className="min-w-0 flex-1 text-left"
                    onClick={() => setSelectedVoiceId(voice.voice_id)}
                  >
                    <p className="truncate text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                      {voice.display_name}
                    </p>
                    <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                      {voice.voice_id} • {voice.language.toUpperCase()}
                    </p>
                  </button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => {
                      void deleteVoice(voice.voice_id, voice.owner ?? "");
                    }}
                    aria-label={`Delete ${voice.display_name}`}
                  >
                    <Trash2 className="h-4 w-4 text-red-500" />
                  </Button>
                </div>
              ))
            )}
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300 md:col-span-3">
              Text to synthesize
              <Textarea
                value={synthesisText}
                onChange={(event) => setSynthesisText(event.target.value)}
                className="mt-1 min-h-[90px] text-sm"
                placeholder="Type text for cloned voice synthesis..."
                disabled={isSynthesizing}
              />
            </label>

            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
              Speed ({speed.toFixed(2)})
              <Input
                type="range"
                min={0.5}
                max={2}
                step={0.05}
                value={speed}
                onChange={(event) => setSpeed(Number(event.target.value))}
                disabled={isSynthesizing}
              />
            </label>
            <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
              Pitch ({pitch.toFixed(2)})
              <Input
                type="range"
                min={0.5}
                max={2}
                step={0.05}
                value={pitch}
                onChange={(event) => setPitch(Number(event.target.value))}
                disabled={isSynthesizing}
              />
            </label>
            <div className="flex items-end">
              <Button
                className="w-full"
                onClick={() => {
                  void handleSynthesize();
                }}
                disabled={!selectedVoiceId || isSynthesizing}
              >
                {isSynthesizing ? <Loader2 className="mr-1 h-4 w-4 animate-spin" /> : <Play className="mr-1 h-4 w-4" />}
                Synthesize
              </Button>
            </div>
          </div>

          {audioUrl ? (
            <div className="flex items-center gap-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2 dark:border-zinc-700 dark:bg-zinc-800/60">
              <Volume2 className="h-4 w-4 text-brand" />
              <audio
                ref={audioRef}
                controls
                src={audioUrl}
                onPlay={() => setIsPlaying(true)}
                onPause={() => setIsPlaying(false)}
                className="w-full"
              />
              <span className="text-[11px] text-zinc-500 dark:text-zinc-400">
                {isPlaying ? "Playing" : "Ready"}
              </span>
            </div>
          ) : null}
        </section>
      </div>
    </div>
  );
}
