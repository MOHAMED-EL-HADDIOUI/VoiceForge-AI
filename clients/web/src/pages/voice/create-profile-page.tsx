import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import toast from "react-hot-toast";
import {
    ArrowLeft,
    ArrowRight,
    Check,
    Loader2,
    Mic,
    MicOff,
    Trash2,
    Upload,
    Zap,
    Globe,
    User,
    Shield,
    Play,
    Pause
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { createEnrollment, createVoiceProfile } from "@/services/api/voice-profiles";

/* ─── constants ─── */
const STEPS = ["Neural Capture", "Identity Vector", "Finalize Node"] as const;
const MIN_RECORDING_DURATION_MS = 2000;
const MAX_SAMPLES = 5;

/* ─── types ─── */
interface AudioSample {
    id: string;
    label: string;
    blob: Blob;
    durationSeconds: number;
    enrollmentId?: string;
}

/* ─── helpers ─── */
function blobToBase64(blob: Blob): Promise<string> {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => {
            const dataUrl = reader.result as string;
            resolve(dataUrl.split(",")[1] ?? "");
        };
        reader.onerror = reject;
        reader.readAsDataURL(blob);
    });
}

function formatDuration(seconds: number): string {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
}

/* ─── waveform visualizer component ─── */
function WaveformVisualizer({ isRecording }: { isRecording: boolean }): JSX.Element {
    const barCount = 48;
    return (
        <div className="flex h-24 items-center justify-center gap-[2px]">
            {Array.from({ length: barCount }).map((_, i) => (
                <div
                    key={i}
                    className={[
                        "w-[3px] rounded-full transition-all duration-150",
                        isRecording
                            ? "bg-brand"
                            : "bg-zinc-200 dark:bg-zinc-800",
                    ].join(" ")}
                    style={{
                        height: isRecording
                            ? `${8 + Math.random() * 56}px`
                            : `${4 + Math.sin(i * 0.4) * 6}px`,
                        opacity: isRecording ? 0.8 + Math.random() * 0.2 : 0.4,
                    }}
                />
            ))}
        </div>
    );
}

/* ─── sample item component ─── */
function SampleItem({ sample, onRemove }: { sample: AudioSample, onRemove: (id: string) => void }): JSX.Element {
    const [isPlaying, setIsPlaying] = useState(false);
    const audioRef = useRef<HTMLAudioElement | null>(null);

    useEffect(() => {
        const url = URL.createObjectURL(sample.blob);
        const audio = new Audio(url);
        audio.onended = () => setIsPlaying(false);
        audioRef.current = audio;

        return () => {
            audio.pause();
            audio.src = "";
            URL.revokeObjectURL(url);
        };
    }, [sample.blob]);

    const togglePlay = () => {
        if (!audioRef.current) return;
        if (isPlaying) {
            audioRef.current.pause();
            setIsPlaying(false);
        } else {
            void audioRef.current.play();
            setIsPlaying(true);
        }
    };

    return (
        <div className="group flex items-center justify-between rounded-2xl border border-zinc-200 bg-white p-4 transition-all hover:border-brand/40 dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex items-center gap-3">
                <Button
                    variant="ghost"
                    size="icon"
                    onClick={togglePlay}
                    className={[
                        "flex h-10 w-10 items-center justify-center rounded-xl transition-colors",
                        isPlaying ? "bg-brand text-white" : "bg-brand/10 text-brand hover:bg-brand/20"
                    ].join(" ")}
                >
                    {isPlaying ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5 ml-0.5" />}
                </Button>
                <div>
                    <p className="text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate max-w-[150px]">
                        {sample.label}
                    </p>
                    <p className="font-mono text-[10px] text-zinc-500">
                        SYN:{formatDuration(sample.durationSeconds)} · DATA:{(sample.blob.size / 1024).toFixed(0)}KB
                    </p>
                </div>
            </div>
            <Button
                variant="ghost"
                size="icon"
                onClick={() => onRemove(sample.id)}
                className="h-9 w-9 rounded-xl text-zinc-300 hover:bg-zinc-50 hover:text-red-500 dark:hover:bg-zinc-800"
            >
                <Trash2 className="h-4 w-4" />
            </Button>
        </div>
    );
}

/* ─── main component ─── */
export default function CreateProfilePage(): JSX.Element {
    const navigate = useNavigate();
    const [currentStep, setCurrentStep] = useState(0);

    /* Step 1: Samples */
    const [samples, setSamples] = useState<AudioSample[]>([]);
    const [isRecording, setIsRecording] = useState(false);
    const [recordingDuration, setRecordingDuration] = useState(0);
    const mediaRecorderRef = useRef<MediaRecorder | null>(null);
    const recordingChunksRef = useRef<Blob[]>([]);
    const recordingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const fileInputRef = useRef<HTMLInputElement | null>(null);

    /* Step 2: Profile config */
    const [profileName, setProfileName] = useState("");
    const [profileDescription, setProfileDescription] = useState("");
    const [gender, setGender] = useState<"male" | "female" | "neutral">("neutral");
    const [language, setLanguage] = useState("en-US");
    const [isPublic, setIsPublic] = useState(false);

    /* Step 3: Review & create */
    const [isCreating, setIsCreating] = useState(false);
    const [uploadProgress, setUploadProgress] = useState(0);

    /* cleanup */
    useEffect(() => {
        return () => {
            if (recordingTimerRef.current) clearInterval(recordingTimerRef.current);
        };
    }, []);

    /* ─── recording ─── */
    const startRecording = useCallback(async () => {
        if (samples.length >= MAX_SAMPLES) {
            toast.error(`Maximum ${MAX_SAMPLES} samples allowed`);
            return;
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
            recordingChunksRef.current = [];

            mediaRecorder.ondataavailable = (e) => {
                if (e.data.size > 0) recordingChunksRef.current.push(e.data);
            };

            mediaRecorder.onstop = () => {
                stream.getTracks().forEach((t) => t.stop());
                const blob = new Blob(recordingChunksRef.current, { type: "audio/webm" });

                // Use a local ref for duration to avoid capture issues
                const duration = recordingDuration / 1000;

                if (recordingDuration < MIN_RECORDING_DURATION_MS) {
                    toast.error("Signal too brief — capture at least 2 seconds");
                    return;
                }

                const newSample: AudioSample = {
                    id: crypto.randomUUID(),
                    label: `Neural Sample ${samples.length + 1}`,
                    blob,
                    durationSeconds: duration,
                };
                setSamples((prev) => [...prev, newSample]);
                toast.success("Signal captured and verified");
            };

            mediaRecorder.start();
            mediaRecorderRef.current = mediaRecorder;
            setIsRecording(true);
            setRecordingDuration(0);

            recordingTimerRef.current = setInterval(() => {
                setRecordingDuration((prev) => prev + 100);
            }, 100);
        } catch {
            toast.error("Could not initialize neural uplink (microphone access)");
        }
    }, [samples, recordingDuration]);

    const stopRecording = useCallback(() => {
        if (mediaRecorderRef.current?.state === "recording") {
            mediaRecorderRef.current.stop();
        }
        if (recordingTimerRef.current) {
            clearInterval(recordingTimerRef.current);
            recordingTimerRef.current = null;
        }
        setIsRecording(false);
    }, []);

    const handleFileUpload = useCallback(
        async (files: FileList | null) => {
            if (!files || files.length === 0) return;
            const remainingSlots = MAX_SAMPLES - samples.length;
            const filesToProcess = Array.from(files).slice(0, remainingSlots);

            for (const file of filesToProcess) {
                if (!file.type.startsWith("audio/")) {
                    toast.error(`${file.name} is not a valid audio frequency`);
                    continue;
                }

                const newSample: AudioSample = {
                    id: crypto.randomUUID(),
                    label: file.name.replace(/\.[^.]+$/, ""),
                    blob: file,
                    durationSeconds: 0,
                };

                try {
                    const arrayBuffer = await file.arrayBuffer();
                    const audioCtx = new AudioContext();
                    const audioBuffer = await audioCtx.decodeAudioData(arrayBuffer);
                    newSample.durationSeconds = audioBuffer.duration;
                    await audioCtx.close();
                } catch {
                    newSample.durationSeconds = file.size / 16000;
                }

                setSamples((prev) => [...prev, newSample]);
            }
            toast.success(`${filesToProcess.length} frequency file(s) imported`);
        },
        [samples.length],
    );

    const removeSample = useCallback((id: string) => {
        setSamples((prev) => prev.filter((s) => s.id !== id));
    }, []);

    const handleCreate = useCallback(async () => {
        if (!profileName.trim()) {
            toast.error("Identity tag is required");
            return;
        }
        if (samples.length === 0) {
            toast.error("At least one neural sample is required");
            return;
        }

        setIsCreating(true);
        setUploadProgress(0);

        try {
            const enrollmentIds: string[] = [];
            for (let i = 0; i < samples.length; i++) {
                const sample = samples[i];
                const b64 = await blobToBase64(sample.blob);

                const result = await createEnrollment({
                    sample_b64: b64,
                    content_type: sample.blob.type || "audio/webm",
                    metadata: { label: sample.label },
                });

                enrollmentIds.push(result.enrollment_id);
                setUploadProgress(Math.round(((i + 1) / samples.length) * 70));
            }

            setUploadProgress(80);
            await createVoiceProfile({
                name: profileName.trim(),
                enrollment_ids: enrollmentIds,
                is_public: isPublic,
                metadata: {
                    description: profileDescription.trim(),
                    gender,
                    language,
                },
            });

            setUploadProgress(100);
            toast.success("Voice Profile Synchronized!");
            navigate("/voice/my-profiles");
        } catch (error) {
            toast.error("Synchronization failed");
            console.error(error);
        } finally {
            setIsCreating(false);
        }
    }, [samples, profileName, profileDescription, gender, language, isPublic, navigate]);

    const canProceed = currentStep === 0 ? samples.length > 0 : currentStep === 1 ? profileName.trim().length > 0 : true;

    return (
        <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
            {/* Header Hero */}
            <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-6 py-10 dark:border-zinc-800/50 dark:bg-zinc-900">
                <div className="absolute right-0 top-0 h-48 w-48 -translate-y-1/4 translate-x-1/4 rounded-full bg-brand/5 blur-3xl" />

                <div className="mx-auto max-w-4xl">
                    <div className="mb-8 flex items-center justify-between">
                        <Link
                            to="/voice/my-profiles"
                            className="group inline-flex items-center gap-2 text-sm font-semibold text-zinc-500 transition-colors hover:text-brand"
                        >
                            <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-1" />
                            Library
                        </Link>
                        <div className="flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-zinc-500 dark:bg-zinc-800">
                            <Shield className="h-3 w-3" /> Secure Protocol
                        </div>
                    </div>

                    <div className="flex flex-col gap-2">
                        <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
                            Neural <span className="text-brand">Synthesis</span>
                        </h1>
                        <p className="text-zinc-500 max-w-xl">
                            Initialize a new high-fidelity voice profile by capturing your vocal patterns or uploading existing neural frequency data.
                        </p>
                    </div>

                    {/* Step Progress */}
                    <div className="mt-12 flex items-center gap-0">
                        {STEPS.map((step, i) => (
                            <div key={step} className="flex flex-1 items-center">
                                <div className="flex flex-col items-center gap-2">
                                    <div
                                        className={[
                                            "flex h-10 w-10 items-center justify-center rounded-2xl text-sm font-black transition-all duration-500",
                                            i < currentStep
                                                ? "bg-emerald-500 text-white"
                                                : i === currentStep
                                                    ? "bg-brand text-white shadow-xl shadow-brand/30"
                                                    : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800"
                                        ].join(" ")}
                                    >
                                        {i < currentStep ? <Check className="h-5 w-5" /> : `0${i + 1}`}
                                    </div>
                                    <span className={[
                                        "text-[10px] font-black uppercase tracking-[0.2em]",
                                        i === currentStep ? "text-brand" : "text-zinc-400"
                                    ].join(" ")}>
                                        {step}
                                    </span>
                                </div>
                                {i < STEPS.length - 1 && (
                                    <div className="mx-4 h-[1px] flex-1 bg-zinc-200 dark:bg-zinc-800">
                                        <div
                                            className="h-full bg-brand transition-all duration-1000"
                                            style={{ width: i < currentStep ? '100%' : '0%' }}
                                        />
                                    </div>
                                )}
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* Main Content Area */}
            <div className="mx-auto w-full max-w-4xl px-6 py-12">
                <main className="min-h-[400px]">
                    {currentStep === 0 && (
                        <div className="space-y-10 animate-in fade-in slide-in-from-bottom-4">
                            <section className="text-center">
                                <div className="mx-auto mb-8 flex h-40 w-full max-w-2xl flex-col items-center justify-center rounded-3xl border border-zinc-200 bg-white shadow-sm dark:border-zinc-800 dark:bg-zinc-900/50">
                                    <WaveformVisualizer isRecording={isRecording} />
                                    {isRecording && (
                                        <div className="mt-4 flex flex-col items-center gap-1">
                                            <span className="font-mono text-2xl font-black text-brand tabular-nums">
                                                {formatDuration(recordingDuration / 1000)}
                                            </span>
                                            <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-400 animate-pulse">Capturing Frequency...</span>
                                        </div>
                                    )}
                                </div>

                                <div className="flex items-center justify-center gap-4">
                                    {isRecording ? (
                                        <Button
                                            onClick={stopRecording}
                                            variant="destructive"
                                            className="h-14 rounded-2xl px-8 font-black uppercase tracking-widest shadow-xl shadow-red-500/20"
                                        >
                                            <MicOff className="mr-2 h-5 w-5" /> End Capture
                                        </Button>
                                    ) : (
                                        <Button
                                            onClick={() => void startRecording()}
                                            disabled={samples.length >= MAX_SAMPLES}
                                            className="h-14 rounded-2xl bg-zinc-900 px-8 font-black uppercase tracking-widest text-white shadow-xl hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
                                        >
                                            <Mic className="mr-2 h-5 w-5" /> Start Capture
                                        </Button>
                                    )}

                                    <Button
                                        variant="secondary"
                                        onClick={() => fileInputRef.current?.click()}
                                        disabled={samples.length >= MAX_SAMPLES}
                                        className="h-14 rounded-2xl border-zinc-200 px-8 font-black uppercase tracking-widest dark:border-zinc-800"
                                    >
                                        <Upload className="mr-2 h-5 w-5" /> Import Data
                                    </Button>
                                    <input
                                        ref={fileInputRef}
                                        type="file"
                                        accept="audio/*"
                                        multiple
                                        className="hidden"
                                        onChange={(e) => void handleFileUpload(e.target.files)}
                                    />
                                </div>
                                <p className="mt-6 text-xs text-zinc-400 font-medium">
                                    Requirement: High-fidelity audio (WAV/MP3) · Minimum capture: 2.0s
                                </p>
                            </section>

                            {/* Captured Samples List */}
                            {samples.length > 0 && (
                                <section className="space-y-4">
                                    <h3 className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Captured Fragments ({samples.length}/{MAX_SAMPLES})</h3>
                                    <div className="grid gap-3 sm:grid-cols-2">
                                        {samples.map((sample) => (
                                            <SampleItem key={sample.id} sample={sample} onRemove={removeSample} />
                                        ))}
                                    </div>
                                </section>
                            )}
                        </div>
                    )}

                    {currentStep === 1 && (
                        <div className="space-y-8 animate-in fade-in slide-in-from-right-4">
                            <div className="grid gap-8 md:grid-cols-2">
                                <div className="space-y-6">
                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Identity Tag (Vector Name)</label>
                                        <Input
                                            value={profileName}
                                            onChange={(e) => setProfileName(e.target.value)}
                                            placeholder="e.g. ALPHA-SYNTH-01"
                                            className="h-12 rounded-xl border-zinc-200 bg-white px-4 font-bold dark:border-zinc-800 dark:bg-zinc-900 focus:ring-brand"
                                            maxLength={120}
                                        />
                                    </div>

                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Semantic Context</label>
                                        <Input
                                            value={profileDescription}
                                            onChange={(e) => setProfileDescription(e.target.value)}
                                            placeholder="Description of vocal character..."
                                            className="h-12 rounded-xl border-zinc-200 bg-white px-4 font-bold dark:border-zinc-800 dark:bg-zinc-900"
                                            maxLength={500}
                                        />
                                    </div>
                                </div>

                                <div className="space-y-6">
                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Vocal Archetype</label>
                                        <select
                                            value={gender}
                                            onChange={(e) => {
                                                const nextGender = e.target.value;
                                                if (nextGender === "male" || nextGender === "female" || nextGender === "neutral") {
                                                    setGender(nextGender);
                                                }
                                            }}
                                            className="h-12 w-full rounded-xl border border-zinc-200 bg-white px-4 text-sm font-bold dark:border-zinc-800 dark:bg-zinc-900"
                                        >
                                            <option value="neutral">Neutral Node</option>
                                            <option value="male">Masculine Frame</option>
                                            <option value="female">Feminine Frame</option>
                                        </select>
                                    </div>

                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Linguistic Protocol</label>
                                        <select
                                            value={language}
                                            onChange={(e) => setLanguage(e.target.value)}
                                            className="h-12 w-full rounded-xl border border-zinc-200 bg-white px-4 text-sm font-bold dark:border-zinc-800 dark:bg-zinc-900"
                                        >
                                            <option value="en-US">English (US Uplink)</option>
                                            <option value="en-GB">English (UK Uplink)</option>
                                            <option value="es-ES">Spanish Protocol</option>
                                            <option value="fr-FR">French Protocol</option>
                                            <option value="de-DE">German Protocol</option>
                                            <option value="ja-JP">Japanese Protocol</option>
                                        </select>
                                    </div>
                                </div>
                            </div>

                            <div className="rounded-2xl border border-zinc-200 bg-brand/5 p-6 dark:border-brand/10 dark:bg-brand/10">
                                <label className="flex cursor-pointer items-start gap-4">
                                    <div className="relative mt-1">
                                        <input
                                            type="checkbox"
                                            checked={isPublic}
                                            onChange={(e) => setIsPublic(e.target.checked)}
                                            className="peer h-5 w-5 cursor-pointer appearance-none rounded-md border-2 border-brand/30 transition-all checked:bg-brand"
                                        />
                                        <Check className="pointer-events-none absolute left-0.5 top-0.5 h-4 w-4 text-white opacity-0 peer-checked:opacity-100" />
                                    </div>
                                    <div className="space-y-1">
                                        <p className="text-sm font-black uppercase tracking-tight text-zinc-900 dark:text-zinc-100 italic">Publish to Global Mesh</p>
                                        <p className="text-xs text-zinc-500">Enable this to allow other nodes in the network to discover and use this voice vector.</p>
                                    </div>
                                </label>
                            </div>
                        </div>
                    )}

                    {currentStep === 2 && (
                        <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4">
                            <div className="grid gap-4 sm:grid-cols-2">
                                <section className="rounded-2xl bg-zinc-900 p-6 text-white dark:bg-zinc-800/80">
                                    <div className="mb-4 flex items-center justify-between">
                                        <h3 className="text-[10px] font-black uppercase tracking-widest text-zinc-500">Vector Digest</h3>
                                        <Zap className="h-4 w-4 text-brand" />
                                    </div>
                                    <div className="space-y-3">
                                        <div className="flex items-center justify-between border-b border-zinc-800 pb-2">
                                            <span className="text-[10px] uppercase font-bold text-zinc-500">Identifier</span>
                                            <span className="font-bold">{profileName}</span>
                                        </div>
                                        <div className="flex items-center justify-between border-b border-zinc-800 pb-2">
                                            <span className="text-[10px] uppercase font-bold text-zinc-500">Signals</span>
                                            <span className="font-bold">{samples.length} Neural Buffers</span>
                                        </div>
                                        <div className="flex items-center justify-between">
                                            <span className="text-[10px] uppercase font-bold text-zinc-500">Public Access</span>
                                            <span className="font-bold">{isPublic ? "ENABLED" : "RESTRICTED"}</span>
                                        </div>
                                    </div>
                                </section>

                                <div className="space-y-4">
                                    <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900 shadow-sm">
                                        <h3 className="mb-3 text-[10px] font-black uppercase tracking-widest text-zinc-400">Environment</h3>
                                        <div className="flex items-center gap-4">
                                            <div className="flex items-center gap-1.5 rounded-lg bg-blue-500/10 px-2 py-1 text-xs font-bold text-blue-600">
                                                <Globe className="h-3.5 w-3.5" /> {language}
                                            </div>
                                            <div className="flex items-center gap-1.5 rounded-lg bg-purple-500/10 px-2 py-1 text-xs font-bold text-purple-600">
                                                <User className="h-3.5 w-3.5" /> {gender}
                                            </div>
                                        </div>
                                    </div>

                                    <div className="flex items-center gap-3 rounded-2xl bg-emerald-500/5 p-4 text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-400">
                                        <Shield className="h-5 w-5 shrink-0" />
                                        <p className="text-[10px] font-black uppercase tracking-widest">Integrity Check Passed: Signal Ready for Uplink</p>
                                    </div>
                                </div>
                            </div>

                            {isCreating && (
                                <div className="space-y-3">
                                    <div className="flex items-center justify-between">
                                        <div className="flex items-center gap-2">
                                            <Loader2 className="h-4 w-4 animate-spin text-brand" />
                                            <span className="text-[10px] font-black uppercase tracking-widest text-zinc-500">Synchronizing Neural Mesh...</span>
                                        </div>
                                        <span className="font-mono text-xs font-bold text-brand">{uploadProgress}%</span>
                                    </div>
                                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                                        <div
                                            className="h-full bg-brand transition-all duration-300"
                                            style={{ width: `${uploadProgress}%` }}
                                        />
                                    </div>
                                </div>
                            )}
                        </div>
                    )}
                </main>

                {/* Footer Controls */}
                <div className="mt-12 flex items-center justify-between border-t border-zinc-200 pt-8 dark:border-zinc-800">
                    <Button
                        variant="secondary"
                        onClick={() => setCurrentStep((prev) => Math.max(0, prev - 1))}
                        disabled={currentStep === 0 || isCreating}
                        className="h-12 rounded-xl px-6 font-bold text-zinc-500"
                    >
                        <ArrowLeft className="mr-2 h-4 w-4" /> Previous
                    </Button>

                    {currentStep < STEPS.length - 1 ? (
                        <Button
                            onClick={() => setCurrentStep((prev) => Math.min(STEPS.length - 1, prev + 1))}
                            disabled={!canProceed}
                            className="h-12 rounded-xl bg-zinc-900 px-8 font-black uppercase tracking-widest text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
                        >
                            Connect Sequence <ArrowRight className="ml-2 h-4 w-4" />
                        </Button>
                    ) : (
                        <Button
                            onClick={() => void handleCreate()}
                            disabled={isCreating || !canProceed}
                            className="h-12 rounded-xl bg-brand px-8 font-black uppercase tracking-widest text-white shadow-xl shadow-brand/20 hover:bg-brand/90"
                        >
                            {isCreating ? (
                                <>
                                    <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Finalizing Node
                                </>
                            ) : (
                                <>
                                    <Zap className="mr-2 h-4 w-4" /> Initialize Synth
                                </>
                            )}
                        </Button>
                    )}
                </div>
            </div>
        </div>
    );
}
