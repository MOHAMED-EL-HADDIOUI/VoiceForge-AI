import { useEffect, useState, useRef } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import {
    ArrowLeft,
    Calendar,
    Check,
    Globe,
    Lock,
    Mic2,
    Music,
    Share2,
    Pencil,
    Shield,
    Activity,
    Info,
    ChevronRight,
    Zap,
    User,
    Play,
    Pause,
    BarChart3
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
    getVoiceProfile,
    previewVoiceProfile,
    setVoiceProfileVisibility,
} from "@/services/api/voice-profiles";
import { usePreferencesStore } from "@/store/preferences-store";
import type { VoiceProfile } from "@/types/voice";
import { AudioStreamPlayer } from "@/services/audio/audio-stream-player";

export default function ProfileDetailPage(): JSX.Element {
    const navigate = useNavigate();
    const { profileId } = useParams<{ profileId: string }>();
    const [profile, setProfile] = useState<VoiceProfile | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isPreviewing, setIsPreviewing] = useState(false);

    const audioPlayerRef = useRef<AudioStreamPlayer | null>(null);

    const currentVoiceId = usePreferencesStore((state) => state.voice.voiceProfileId);
    const setVoicePreferences = usePreferencesStore((state) => state.setVoicePreferences);

    const isActive = currentVoiceId === profileId;

    useEffect(() => {
        if (!audioPlayerRef.current) {
            audioPlayerRef.current = new AudioStreamPlayer();
        }
        return () => {
            audioPlayerRef.current?.stop();
        };
    }, []);

    useEffect(() => {
        if (!profileId) return;
        const load = async () => {
            try {
                const data = await getVoiceProfile(profileId);
                setProfile(data);
            } catch {
                toast.error("Failed to load voice profile");
                navigate("/voice/my-profiles");
            } finally {
                setIsLoading(false);
            }
        };
        void load();
    }, [profileId, navigate]);

    const handlePreview = async () => {
        if (!profileId) return;

        if (isPreviewing) {
            audioPlayerRef.current?.stop();
            setIsPreviewing(false);
            return;
        }

        setIsPreviewing(true);
        try {
            const previewText = `Greetings. This is a neural simulation of the ${profile?.name ?? 'selected'} voice pattern.`;
            const result = await previewVoiceProfile(profileId, previewText);
            if (result.ok && result.audio_b64) {
                toast.success(`Synthesizing preview...`);
                await audioPlayerRef.current?.enqueue(result.audio_b64);
                // Simple timeout for demo purposes to reset state
                setTimeout(() => setIsPreviewing(false), 5000);
            } else {
                setIsPreviewing(false);
            }
        } catch {
            toast.error("Preview synthesis failed");
            setIsPreviewing(false);
        }
    };

    const handleActivate = () => {
        if (!profile) return;
        setVoicePreferences({
            voiceProfileId: profile.id,
            voiceName: profile.name,
        });
        toast.success(`Neural Node active: "${profile.name}"`);
    };

    const handleToggleVisibility = async () => {
        if (!profile) return;
        try {
            await setVoiceProfileVisibility(profile.id, {
                is_public: !profile.is_public,
            });
            setProfile({ ...profile, is_public: !profile.is_public });
            toast.success(
                profile.is_public ? "Voice decoupled from global network" : "Voice broadcasted to global network",
            );
        } catch {
            toast.error("Visibility protocol update failed");
        }
    };

    if (isLoading) {
        return (
            <div className="flex h-full items-center justify-center bg-zinc-50 dark:bg-zinc-950">
                <div className="flex flex-col items-center gap-4">
                    <div className="h-12 w-12 rounded-full border-4 border-zinc-200 border-t-brand animate-spin dark:border-zinc-800 dark:border-t-brand" />
                    <p className="text-sm font-medium text-zinc-500 animate-pulse">Retrieving Neural Pattern...</p>
                </div>
            </div>
        );
    }

    if (!profile) {
        return (
            <div className="flex h-full flex-col items-center justify-center gap-6 bg-zinc-50 dark:bg-zinc-950">
                <div className="flex h-20 w-20 items-center justify-center rounded-2xl bg-zinc-100 dark:bg-zinc-800/50">
                    <Info className="h-10 w-10 text-zinc-400" />
                </div>
                <div className="text-center">
                    <h2 className="text-2xl font-black text-zinc-900 dark:text-zinc-100">Pattern Not Found</h2>
                    <p className="mt-2 text-zinc-500 max-w-sm">The requested neural voice profile doesn't exist or access credentials are missing.</p>
                </div>
                <Button onClick={() => navigate("/voice/my-profiles")} className="bg-brand hover:bg-brand/90 font-bold rounded-xl h-12 px-8">
                    Return to Library
                </Button>
            </div>
        );
    }

    const metadata = profile.metadata ?? {};

    return (
        <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
            {/* Hero Section */}
            <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-6 pb-12 pt-10 dark:border-zinc-800/50 dark:bg-zinc-900">
                <div className="absolute right-0 top-0 h-64 w-64 -translate-y-1/4 translate-x-1/4 rounded-full bg-brand/5 blur-3xl pointer-events-none" />
                <div className="absolute bottom-0 left-0 h-48 w-48 translate-y-1/2 -translate-x-1/4 rounded-full bg-purple-500/5 blur-3xl pointer-events-none" />

                <div className="mx-auto max-w-6xl relative z-10">
                    <div className="mb-8 items-center justify-between gap-6 md:flex">
                        <Link
                            to="/voice/my-profiles"
                            className="group inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-zinc-500 transition-colors hover:text-brand"
                        >
                            <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-1" />
                            Return to Library
                        </Link>

                        <div className="mt-4 flex flex-wrap items-center gap-3 md:mt-0">
                            <span className={[
                                "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[10px] font-black uppercase tracking-widest border",
                                profile.is_public
                                    ? "bg-blue-50 text-blue-600 border-blue-100 dark:bg-blue-900/20 dark:text-blue-400 dark:border-blue-900/30"
                                    : "bg-zinc-100 text-zinc-500 border-zinc-200 dark:bg-zinc-800 dark:border-zinc-700"
                            ].join(" ")}>
                                {profile.is_public ? <Globe className="h-3 w-3" /> : <Lock className="h-3 w-3" />}
                                {profile.is_public ? "Public Node" : "Private Node"}
                            </span>
                            {isActive && (
                                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-white shadow-lg shadow-emerald-500/20">
                                    <Zap className="h-3 w-3 fill-current" /> Active Protocol
                                </span>
                            )}
                        </div>
                    </div>

                    <div className="flex flex-col md:flex-row md:items-end justify-between gap-8">
                        <div className="flex flex-col md:flex-row md:items-center gap-8">
                            <div className={[
                                "relative flex h-24 w-24 shrink-0 items-center justify-center rounded-3xl shadow-2xl transition-all duration-500",
                                isActive
                                    ? "bg-emerald-500 text-white shadow-emerald-500/30 scale-105"
                                    : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800"
                            ].join(" ")}>
                                <Mic2 className="h-10 w-10" />
                                {isActive && (
                                    <div className="absolute -bottom-2 -right-2 h-6 w-6 rounded-full bg-white flex items-center justify-center shadow-md">
                                        <div className="h-3 w-3 rounded-full bg-emerald-500 animate-pulse" />
                                    </div>
                                )}
                            </div>

                            <div className="space-y-2">
                                <h1 className="text-4xl md:text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
                                    {profile.name}
                                </h1>
                                <div className="flex flex-wrap items-center gap-4 text-xs font-bold uppercase tracking-wider text-zinc-500">
                                    <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-zinc-50 dark:bg-zinc-800/50">
                                        <Activity className="h-3.5 w-3.5 text-brand" />
                                        <span>High Fidelity</span>
                                    </div>
                                    <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-zinc-50 dark:bg-zinc-800/50">
                                        <Music className="h-3.5 w-3.5" />
                                        <span>{profile.enrollment_ids.length} Samples</span>
                                    </div>
                                    <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-zinc-50 dark:bg-zinc-800/50">
                                        <Calendar className="h-3.5 w-3.5" />
                                        <span>{profile.created_at ? new Date(profile.created_at).toLocaleDateString() : 'N/A'}</span>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <div className="flex flex-col sm:flex-row items-center gap-3 w-full md:w-auto">
                            {/* Preview Button */}
                            <Button
                                variant={isPreviewing ? "default" : "secondary"}
                                onClick={handlePreview}
                                className={[
                                    "h-12 w-full sm:w-auto font-bold rounded-xl transition-all",
                                    isPreviewing ? "bg-brand text-white shadow-lg shadow-brand/20" : "bg-white border border-zinc-200 hover:bg-zinc-50 dark:bg-zinc-800 dark:border-zinc-700 dark:hover:bg-zinc-700"
                                ].join(" ")}
                            >
                                {isPreviewing ? (
                                    <>
                                        <Pause className="mr-2 h-4 w-4" /> Stop Preview
                                    </>
                                ) : (
                                    <>
                                        <Play className="mr-2 h-4 w-4" /> Test Synthesis
                                    </>
                                )}
                            </Button>

                            {/* Activation Button */}
                            {isActive ? (
                                <Button
                                    disabled
                                    className="h-12 w-full sm:w-auto bg-emerald-500/10 text-emerald-600 border border-emerald-500/20 font-bold rounded-xl opacity-100 dark:text-emerald-400"
                                >
                                    <Check className="mr-2 h-4 w-4" />
                                    Node Active
                                </Button>
                            ) : (
                                <Button
                                    onClick={handleActivate}
                                    className="h-12 w-full sm:w-auto bg-zinc-900 font-bold text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 rounded-xl shadow-xl shadow-zinc-900/10"
                                >
                                    <Zap className="mr-2 h-4 w-4" />
                                    Activate Node
                                </Button>
                            )}
                        </div>
                    </div>
                </div>
            </div>

            {/* Content Grid */}
            <div className="mx-auto w-full max-w-6xl p-8">
                <div className="grid gap-8 lg:grid-cols-3">
                    {/* Left Column: Core Info */}
                    <div className="space-y-8 lg:col-span-2">
                        {/* Description */}
                        <section className="group rounded-3xl border border-zinc-200 bg-white p-1 shadow-sm transition-all hover:shadow-md hover:border-brand/20 dark:border-zinc-800 dark:bg-zinc-900/50">
                            <div className="px-7 py-6 border-b border-zinc-100 dark:border-zinc-800">
                                <div className="flex items-center gap-3">
                                    <div className="h-8 w-8 rounded-lg bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-500">
                                        <BarChart3 className="h-4 w-4" />
                                    </div>
                                    <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Neural Parameters</h2>
                                </div>
                            </div>
                            <div className="p-7">
                                <h3 className="mb-3 text-xs font-black uppercase tracking-widest text-zinc-400">Description</h3>
                                {typeof metadata.description === "string" && metadata.description ? (
                                    <p className="text-lg leading-relaxed text-zinc-700 dark:text-zinc-300">
                                        {metadata.description}
                                    </p>
                                ) : (
                                    <div className="flex items-center gap-3 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-800">
                                        <Info className="h-5 w-5 text-zinc-400" />
                                        <p className="text-sm text-zinc-500 italic">No semantic description provided for this node.</p>
                                    </div>
                                )}

                                <div className="mt-8 grid gap-4 sm:grid-cols-2">
                                    <div className="rounded-2xl border border-zinc-100 bg-zinc-50/50 p-5 dark:border-zinc-800 dark:bg-zinc-900/50">
                                        <div className="flex items-center gap-3 mb-3">
                                            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-500/10 text-purple-600">
                                                <User className="h-5 w-5" />
                                            </div>
                                            <div>
                                                <p className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Gender</p>
                                                <p className="font-bold text-zinc-900 dark:text-zinc-100">
                                                    {typeof metadata.gender === "string" ? metadata.gender : "Not Specified"}
                                                </p>
                                            </div>
                                        </div>
                                    </div>
                                    <div className="rounded-2xl border border-zinc-100 bg-zinc-50/50 p-5 dark:border-zinc-800 dark:bg-zinc-900/50">
                                        <div className="flex items-center gap-3 mb-3">
                                            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/10 text-blue-600">
                                                <Globe className="h-5 w-5" />
                                            </div>
                                            <div>
                                                <p className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Language</p>
                                                <p className="font-bold text-zinc-900 dark:text-zinc-100">
                                                    {typeof metadata.language === "string" ? metadata.language : "Universal"}
                                                </p>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </section>
                    </div>

                    {/* Right Column: Actions & Security */}
                    <div className="space-y-6">
                        {/* Quick Edit */}
                        <section className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/50">
                            <h3 className="mb-4 text-xs font-black uppercase tracking-widest text-zinc-400">Node Management</h3>
                            <div className="space-y-3">
                                <Button
                                    onClick={() => navigate(`/voice/profile/${profile.id}/edit`)}
                                    variant="secondary"
                                    className="w-full justify-between font-bold h-12 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white hover:bg-zinc-50 dark:bg-zinc-800 dark:hover:bg-zinc-700"
                                >
                                    <span className="flex items-center gap-2">
                                        <Pencil className="h-4 w-4" />
                                        Re-calibrate Node
                                    </span>
                                    <ChevronRight className="h-4 w-4 text-zinc-400" />
                                </Button>

                                <Button
                                    variant="secondary"
                                    onClick={handleToggleVisibility}
                                    className="w-full justify-between font-bold h-12 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white hover:bg-zinc-50 dark:bg-zinc-800 dark:hover:bg-zinc-700"
                                >
                                    <span className="flex items-center gap-2 text-zinc-600 dark:text-zinc-300">
                                        <Share2 className="h-4 w-4" />
                                        {profile.is_public ? "Set Private" : "Broadcast Public"}
                                    </span>
                                    <ChevronRight className="h-4 w-4 text-zinc-400" />
                                </Button>
                            </div>
                        </section>

                        {/* Security Ledger */}
                        <section className="rounded-3xl bg-zinc-900 p-6 text-white dark:bg-zinc-950 border border-zinc-800">
                            <div className="mb-6 flex items-center justify-between">
                                <h3 className="text-[10px] font-black uppercase tracking-widest text-zinc-500">System Integrity</h3>
                                <Shield className="h-4 w-4 text-emerald-500" />
                            </div>
                            <div className="space-y-4">
                                <div className="flex items-center justify-between border-b border-zinc-800 pb-3 text-xs">
                                    <span className="text-zinc-400 font-medium">Neural Version</span>
                                    <span className="font-mono font-bold text-emerald-400">v2.4.0-Stable</span>
                                </div>
                                <div className="flex items-center justify-between border-b border-zinc-800 pb-3 text-xs">
                                    <span className="text-zinc-400 font-medium">Encryption Std</span>
                                    <span className="font-mono font-bold text-zinc-300">AES-256-GCM</span>
                                </div>
                                <div className="flex flex-col gap-2 text-xs pt-1">
                                    <span className="text-zinc-500 font-bold uppercase tracking-wider">Unique Node ID</span>
                                    <span className="font-mono text-[10px] text-zinc-600 break-all bg-black/20 p-2 rounded-lg border border-zinc-800/50">
                                        {profile.id}
                                    </span>
                                </div>
                            </div>
                        </section>
                    </div>
                </div>
            </div>
        </div>
    );
}
