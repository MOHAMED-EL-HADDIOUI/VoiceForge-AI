import { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { toast } from "react-hot-toast";
import {
    Play,
    Pause,
    Plus,
    Check,
    Search,
    Filter,
    Globe,
    User,
    Mic2,
    Music,
    Info
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
    listMarketplaceProfiles,
    previewVoiceProfile
} from "@/services/api/voice-profiles";
import type { VoiceProfile } from "@/types/voice";
import { usePreferencesStore } from "@/store/preferences-store";
import { AudioStreamPlayer } from "@/services/audio/audio-stream-player";

export default function MarketplacePage(): JSX.Element {
    const [profiles, setProfiles] = useState<VoiceProfile[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [previewingId, setPreviewingId] = useState<string | null>(null);
    const [searchQuery, setSearchQuery] = useState("");

    const audioPlayerRef = useRef<AudioStreamPlayer | null>(null);

    const setVoicePreferences = usePreferencesStore((state) => state.setVoicePreferences);
    const currentVoiceId = usePreferencesStore((state) => state.voice.voiceProfileId);

    useEffect(() => {
        if (!audioPlayerRef.current) {
            audioPlayerRef.current = new AudioStreamPlayer();
        }
        return () => {
            audioPlayerRef.current?.stop();
        };
    }, []);

    useEffect(() => {
        async function load() {
            try {
                const data = await listMarketplaceProfiles();
                // Ensure data is an array
                setProfiles(Array.isArray(data) ? data : []);
            } catch {
                toast.error("Failed to load marketplace voices.");
                // Fallback to empty array on error
                setProfiles([]);
            } finally {
                setIsLoading(false);
            }
        }
        void load();
    }, []);

    const handlePreview = async (id: string, name: string) => {
        if (previewingId === id) {
            audioPlayerRef.current?.stop();
            setPreviewingId(null);
            return;
        }

        // Stop any current playback
        audioPlayerRef.current?.stop();
        setPreviewingId(id);

        try {
            const result = await previewVoiceProfile(id, `Greetings. I am ${name}, and I am ready for neural synthesis.`);
            if (result.ok && result.audio_b64) {
                toast.success(`Playing preview for ${name}`);
                await audioPlayerRef.current?.enqueue(result.audio_b64);
                // We don't necessarily need a timeout now as AudioStreamPlayer handles playback
                // But we might want to reset previewingId when it finishes.
                // For now, we'll keep it simple.
            } else {
                setPreviewingId(null);
            }
        } catch {
            toast.error("Preview failed");
            setPreviewingId(null);
        }
    };

    const filteredProfiles = profiles.filter(p =>
        p.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (typeof p.metadata?.description === 'string' && p.metadata.description.toLowerCase().includes(searchQuery.toLowerCase()))
    );

    if (isLoading) {
        return (
            <div className="flex h-full items-center justify-center bg-zinc-50 dark:bg-zinc-950">
                <div className="flex flex-col items-center gap-4">
                    <div className="relative">
                        <div className="h-12 w-12 rounded-full border-4 border-zinc-200 border-t-brand animate-spin dark:border-zinc-800 dark:border-t-brand" />
                        <Mic2 className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 h-5 w-5 text-brand" />
                    </div>
                    <p className="text-sm font-medium text-zinc-500 animate-pulse">Loading Voice Marketplace...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950">
            {/* Hero Section */}
            <div className="relative overflow-hidden bg-white px-6 py-12 dark:bg-zinc-900 border-b border-zinc-200 dark:border-zinc-800">
                <div className="absolute top-0 right-0 -mr-20 -mt-20 h-64 w-64 rounded-full bg-brand/10 blur-3xl opacity-50" />
                <div className="absolute bottom-0 left-0 -ml-20 -mb-20 h-64 w-64 rounded-full bg-purple-500/10 blur-3xl opacity-50" />

                <div className="relative mx-auto max-w-5xl">
                    <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
                        <div className="max-w-2xl">
                            <div className="inline-flex items-center gap-2 rounded-full bg-brand/10 px-3 py-1 text-xs font-bold text-brand uppercase tracking-wider mb-4">
                                <Globe className="h-3 w-3" />
                                Community Marketplace
                            </div>
                            <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100 sm:text-5xl">
                                Discover Your <span className="text-brand text-gradient-to-r from-brand to-purple-600">AI Voice</span>
                            </h1>
                            <p className="mt-4 text-lg text-zinc-600 dark:text-zinc-400 leading-relaxed">
                                Browse a curated collection of high-quality AI voice profiles created by the community.
                                Find the perfect voice for your next conversation.
                            </p>
                        </div>
                        <div className="flex gap-3">
                            <Link to="/voice/my-profiles">
                                <Button variant="secondary" className="font-semibold shadow-sm">
                                    <Mic2 className="mr-2 h-4 w-4" />
                                    My Voices
                                </Button>
                            </Link>
                            <Link to="/voice/create">
                                <Button className="font-semibold shadow-lg shadow-brand/20">
                                    <Plus className="mr-2 h-4 w-4" />
                                    Create Voice
                                </Button>
                            </Link>
                        </div>
                    </div>

                    {/* Search & Filter Bar */}
                    <div className="mt-10 flex flex-col sm:flex-row gap-4">
                        <div className="relative flex-1">
                            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-5 w-5 text-zinc-400" />
                            <Input
                                placeholder="Search by name, description, or style..."
                                className="pl-11 h-12 bg-zinc-50 dark:bg-zinc-800 border-zinc-200 dark:border-zinc-700 focus:ring-brand"
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                            />
                        </div>
                        <Button variant="secondary" className="h-12 px-6">
                            <Filter className="mr-2 h-4 w-4" />
                            Filters
                        </Button>
                    </div>
                </div>
            </div>

            {/* Profiles Grid */}
            <div className="flex-1 overflow-auto bg-zinc-50 dark:bg-zinc-950 p-6">
                <div className="mx-auto max-w-5xl">
                    {filteredProfiles.length > 0 ? (
                        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
                            {filteredProfiles.map((profile) => {
                                const isActive = currentVoiceId === profile.id;
                                return (
                                    <div
                                        key={profile.id}
                                        className={[
                                            "group relative flex flex-col rounded-2xl border bg-white p-6 transition-all duration-300",
                                            isActive
                                                ? "border-brand ring-1 ring-brand/50 shadow-xl shadow-brand/10 dark:bg-zinc-900"
                                                : "border-zinc-200 hover:border-brand/40 hover:shadow-xl hover:shadow-zinc-200/50 dark:border-zinc-800 dark:bg-zinc-900/60 dark:hover:border-brand/40 dark:hover:shadow-brand/5"
                                        ].join(" ")}
                                    >
                                        {/* Status & Preview */}
                                        <div className="flex items-start justify-between mb-4">
                                            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-100 dark:bg-zinc-800 group-hover:bg-brand/10 transition-colors">
                                                <Music className="h-6 w-6 text-zinc-500 group-hover:text-brand transition-colors" />
                                            </div>
                                            <Button
                                                variant="ghost"
                                                size="icon"
                                                className={[
                                                    "h-10 w-10 rounded-full transition-all",
                                                    previewingId === profile.id
                                                        ? "bg-brand/10 text-brand"
                                                        : "bg-zinc-50 text-zinc-400 hover:bg-brand hover:text-white dark:bg-zinc-800 dark:text-zinc-500"
                                                ].join(" ")}
                                                onClick={() => handlePreview(profile.id, profile.name)}
                                            >
                                                {previewingId === profile.id ? (
                                                    <Pause className="h-5 w-5" />
                                                ) : (
                                                    <Play className="h-5 w-5 translate-x-0.5" />
                                                )}
                                            </Button>
                                        </div>

                                        {/* Info */}
                                        <div className="flex-1">
                                            <div className="flex items-center gap-2 mb-1">
                                                <h3 className="font-bold text-zinc-900 dark:text-zinc-100 truncate text-lg">{profile.name}</h3>
                                                {isActive && (
                                                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500 text-white shadow-sm">
                                                        <Check className="h-3 w-3 " />
                                                    </span>
                                                )}
                                            </div>
                                            <div className="flex items-center gap-1.5 text-xs text-zinc-500 mb-3">
                                                <User className="h-3 w-3" />
                                                <span>Community Creator</span>
                                                <span className="mx-1">ÔÇó</span>
                                                <span>{profile.enrollment_ids?.length || 0} base samples</span>
                                            </div>
                                            <p className="text-sm text-zinc-600 dark:text-zinc-400 line-clamp-2 leading-relaxed h-10">
                                                {typeof profile.metadata?.description === 'string'
                                                    ? profile.metadata.description
                                                    : "A high-fidelity AI voice profile optimized for natural conversations and clear articulation."}
                                            </p>
                                        </div>

                                        {/* Tags */}
                                        <div className="mt-4 flex flex-wrap gap-1.5">
                                            {typeof profile.metadata?.gender === "string" && (
                                                <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                                                    {profile.metadata.gender}
                                                </span>
                                            )}
                                            {typeof profile.metadata?.language === "string" && (
                                                <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
                                                    {profile.metadata.language}
                                                </span>
                                            )}
                                            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-blue-600 dark:bg-blue-900/20 dark:text-blue-400">
                                                HD Audio
                                            </span>
                                        </div>

                                        {/* Action Button */}
                                        <div className="mt-6">
                                            <Button
                                                variant={isActive ? "secondary" : "default"}
                                                className={[
                                                    "w-full font-bold h-11",
                                                    isActive ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border-emerald-200 dark:bg-emerald-900/20 dark:text-emerald-400 dark:border-emerald-800" : ""
                                                ].join(" ")}
                                                disabled={isActive}
                                                onClick={() => {
                                                    setVoicePreferences({
                                                        voiceProfileId: profile.id,
                                                        voiceName: profile.name
                                                    });
                                                    toast.success(`Voice set to ${profile.name}`);
                                                }}
                                            >
                                                {isActive ? (
                                                    <>
                                                        <Check className="mr-2 h-4 w-4" />
                                                        Selected Voice
                                                    </>
                                                ) : (
                                                    <>
                                                        Use Voice
                                                    </>
                                                )}
                                            </Button>
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    ) : (
                        <div className="flex flex-col items-center justify-center py-24 text-center">
                            <div className="h-20 w-20 rounded-full bg-zinc-100 flex items-center justify-center mb-6 dark:bg-zinc-800">
                                <Search className="h-10 w-10 text-zinc-300" />
                            </div>
                            <h2 className="text-2xl font-bold text-zinc-900 dark:text-zinc-100 mb-2">No matching voices found</h2>
                            <p className="text-zinc-500 max-w-sm">
                                We couldn't find any voice profiles matching "{searchQuery}".
                                Try other keywords or clear the search.
                            </p>
                            <Button variant="ghost" onClick={() => setSearchQuery("")} className="mt-4 text-brand">
                                Clear search query
                            </Button>
                        </div>
                    )}

                    {/* Footer Info */}
                    <div className="mt-16 rounded-2xl bg-brand/5 border border-brand/10 p-8 flex flex-col md:flex-row items-center justify-between gap-6 dark:bg-brand/10 mb-12">
                        <div className="flex items-center gap-4">
                            <div className="h-12 w-12 rounded-xl bg-brand text-white flex items-center justify-center shadow-lg">
                                <Info className="h-6 w-6" />
                            </div>
                            <div>
                                <h4 className="font-bold text-zinc-900 dark:text-zinc-100">About Voice Credits</h4>
                                <p className="text-sm text-zinc-600 dark:text-zinc-400 max-w-md">
                                    Each voice interaction uses tokens. Premium voices may have different token multipliers based on their complexity.
                                </p>
                            </div>
                        </div>
                        <Link to="/settings" className="shrink-0">
                            <Button variant="secondary" className="border-brand/30 text-brand hover:bg-brand/10">
                                Manage Tokens
                            </Button>
                        </Link>
                    </div>
                </div>
            </div>
        </div>
    );
}
