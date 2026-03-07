import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import {
    Check,
    EyeOff,
    Globe,
    Lock,
    Mic2,
    MoreVertical,
    Pencil,
    Plus,
    Trash2,
    AudioWaveform,
    Share2,
    Zap,
    Activity
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
    DropdownMenuSeparator,
    DropdownMenuLabel
} from "@/components/ui/dropdown-menu";
import {
    deleteVoiceProfile,
    listVoiceProfiles,
    setVoiceProfileVisibility,
} from "@/services/api/voice-profiles";
import { usePreferencesStore } from "@/store/preferences-store";
import type { VoiceProfile } from "@/types/voice";

export default function MyProfilesPage(): JSX.Element {
    const navigate = useNavigate();
    const [profiles, setProfiles] = useState<VoiceProfile[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [togglingId, setTogglingId] = useState<string | null>(null);

    const currentVoiceId = usePreferencesStore((state) => state.voice.voiceProfileId);
    const setVoicePreferences = usePreferencesStore((state) => state.setVoicePreferences);

    useEffect(() => {
        const load = async () => {
            try {
                const data = await listVoiceProfiles(100);
                setProfiles(Array.isArray(data) ? data : []);
            } catch {
                toast.error("Failed to load voice profiles");
            } finally {
                setIsLoading(false);
            }
        };
        void load();
    }, []);

    const handleToggleVisibility = async (profile: VoiceProfile) => {
        setTogglingId(profile.id);
        try {
            await setVoiceProfileVisibility(profile.id, {
                is_public: !profile.is_public,
            });
            setProfiles((prev) =>
                prev.map((p) =>
                    p.id === profile.id ? { ...p, is_public: !p.is_public } : p,
                ),
            );
            toast.success(
                profile.is_public
                    ? "Voice vector secured (Private)"
                    : "Voice vector broadcasted (Public)",
            );
        } catch {
            toast.error("Failed to update visibility protocol");
        } finally {
            setTogglingId(null);
        }
    };

    const handleActivate = (profile: VoiceProfile) => {
        setVoicePreferences({
            voiceProfileId: profile.id,
            voiceName: profile.name,
        });
        toast.success(`Neural Node active: "${profile.name}"`);
    };

    const handleDeactivate = () => {
        setVoicePreferences({
            voiceProfileId: undefined,
            voiceName: "",
        });
        toast.success("Voice profile decoupled");
    };

    const handleDelete = async (profileId: string) => {
        if (!confirm("Confirm deletion of this neural pattern? This action is irreversible.")) {
            return;
        }

        try {
            await deleteVoiceProfile(profileId);
            setProfiles((prev) => prev.filter((p) => p.id !== profileId));
            toast.success("Voice vector terminated");
            if (currentVoiceId === profileId) {
                handleDeactivate();
            }
        } catch {
            toast.error("Deletion protocol failed");
        }
    };

    if (isLoading) {
        return (
            <div className="flex h-full items-center justify-center bg-zinc-50 dark:bg-zinc-950">
                <div className="flex flex-col items-center gap-4">
                    <div className="h-12 w-12 rounded-full border-4 border-zinc-200 border-t-brand animate-spin dark:border-zinc-800 dark:border-t-brand" />
                    <p className="text-sm font-medium text-zinc-500 animate-pulse">Syncing Vocal Database...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
            {/* Hero Header */}
            <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-12 dark:border-zinc-800/50 dark:bg-zinc-900">
                <div className="absolute right-0 top-0 h-64 w-64 -translate-y-1/2 translate-x-1/4 rounded-full bg-emerald-500/5 blur-3xl pointer-events-none" />

                <div className="mx-auto max-w-6xl relative z-10">
                    <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
                        <div>
                            <div className="inline-flex items-center gap-2 rounded-full bg-zinc-100 dark:bg-zinc-800 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-zinc-500 mb-4">
                                <AudioWaveform className="h-3 w-3" />
                                <span>Personal Library</span>
                            </div>
                            <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
                                My Voice <span className="text-zinc-400">Nodes</span>
                            </h1>
                            <p className="mt-2 text-lg text-zinc-500 max-w-xl leading-relaxed">
                                Manage your personalized neural vectors. Activate nodes for synthesis or broadcast them to the global marketplace.
                            </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-3">
                            <Link to="/voice/cloning">
                                <Button variant="secondary" className="h-12 px-6 rounded-xl font-bold">
                                    <Mic2 className="mr-2 h-4 w-4" /> Open Cloning Lab
                                </Button>
                            </Link>
                            <Link to="/voice/create">
                                <Button className="h-12 px-6 font-bold shadow-xl shadow-brand/20 bg-brand hover:bg-brand/90 text-white rounded-xl">
                                    <Plus className="mr-2 h-4 w-4" /> Initialize New Node
                                </Button>
                            </Link>
                        </div>
                    </div>
                </div>
            </div>

            <div className="mx-auto flex h-full w-full max-w-6xl flex-col gap-8 p-8">
                {/* Active Voice Section */}
                {currentVoiceId && (
                    <section className="rounded-3xl border border-emerald-500/20 bg-emerald-500/5 p-1">
                        <div className="flex flex-col md:flex-row items-center justify-between gap-6 rounded-2xl bg-white/50 p-6 dark:bg-zinc-900/50 backdrop-blur-sm">
                            <div className="flex items-center gap-5">
                                <div className="relative">
                                    <div className="absolute -inset-1 rounded-full bg-emerald-500/20 animate-pulse" />
                                    <div className="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-500 text-white shadow-lg shadow-emerald-500/30">
                                        <Zap className="h-7 w-7" />
                                    </div>
                                </div>
                                <div>
                                    <div className="flex items-center gap-2 mb-1">
                                        <h3 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">
                                            {profiles.find((p) => p.id === currentVoiceId)?.name || currentVoiceId}
                                        </h3>
                                        <span className="flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-black uppercase tracking-wider text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-400">
                                            <div className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                                            Online
                                        </span>
                                    </div>
                                    <p className="text-sm font-medium text-emerald-600/80 dark:text-emerald-400/80 flex items-center gap-2">
                                        <Activity className="h-3.5 w-3.5" /> High-Fidelity Synthesis Active
                                    </p>
                                </div>
                            </div>
                            <Button
                                variant="secondary"
                                onClick={handleDeactivate}
                                className="border-red-200 text-red-600 hover:bg-red-50 hover:border-red-300 dark:border-red-900/30 dark:text-red-400 dark:hover:bg-red-900/20 h-10 px-6 font-bold rounded-xl"
                            >
                                Decouple Connection
                            </Button>
                        </div>
                    </section>
                )}

                {/* Profiles Grid */}
                {profiles.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-20 rounded-3xl border border-dashed border-zinc-200 bg-zinc-50/50 dark:border-zinc-800 dark:bg-zinc-900/20">
                        <div className="relative mb-6">
                            <div className="absolute -inset-4 bg-brand/5 rounded-full blur-xl" />
                            <div className="relative flex h-20 w-20 items-center justify-center rounded-2xl bg-white border border-zinc-100 shadow-xl dark:bg-zinc-800 dark:border-zinc-700">
                                <Mic2 className="h-10 w-10 text-zinc-300 dark:text-zinc-600" />
                            </div>
                        </div>
                        <h3 className="text-xl font-bold text-zinc-900 dark:text-zinc-100 mb-2">Neural Database Empty</h3>
                        <p className="text-zinc-500 max-w-sm text-center mb-8">
                            Initialize your first voice vector to begin personalized synthesis.
                        </p>
                        <Link to="/voice/create">
                            <Button className="h-11 px-8 rounded-xl font-bold">
                                <Plus className="mr-2 h-4 w-4" /> Create Profile
                            </Button>
                        </Link>
                    </div>
                ) : (
                    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
                        {profiles.map((profile) => {
                            const isActive = currentVoiceId === profile.id;
                            return (
                                <div
                                    key={profile.id}
                                    className={[
                                        "group relative flex flex-col rounded-2xl border p-6 transition-all duration-300",
                                        isActive
                                            ? "border-emerald-500/50 bg-emerald-50/50 dark:border-emerald-500/30 dark:bg-emerald-900/10 shadow-xl shadow-emerald-500/10"
                                            : "border-zinc-200 bg-white hover:border-brand/30 hover:shadow-xl hover:shadow-brand/5 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700",
                                    ].join(" ")}
                                >
                                    {isActive && (
                                        <div className="absolute top-0 right-0 p-4">
                                            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500 text-white shadow-lg shadow-emerald-500/20">
                                                <Check className="h-3.5 w-3.5" />
                                            </span>
                                        </div>
                                    )}

                                    {/* Card Header */}
                                    <div className="flex items-center gap-4 mb-4">
                                        <div className={[
                                            "flex h-12 w-12 items-center justify-center rounded-xl font-black text-lg shadow-inner",
                                            isActive
                                                ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"
                                                : "bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400"
                                        ].join(" ")}>
                                            {profile.name.substring(0, 1).toUpperCase()}
                                        </div>
                                        <div className="overflow-hidden">
                                            <h3 className="truncate font-bold text-lg text-zinc-900 dark:text-zinc-100">
                                                {profile.name}
                                            </h3>
                                            <div className="flex items-center gap-2 mt-0.5">
                                                <span
                                                    className={[
                                                        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-black uppercase tracking-wider",
                                                        profile.is_public
                                                            ? "bg-blue-50 text-blue-600 dark:bg-blue-900/20 dark:text-blue-400"
                                                            : "bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-500",
                                                    ].join(" ")}
                                                >
                                                    {profile.is_public ? (
                                                        <><Globe className="h-3 w-3" /> Public</>
                                                    ) : (
                                                        <><Lock className="h-3 w-3" /> Private</>
                                                    )}
                                                </span>
                                                <span className="text-[10px] text-zinc-400 font-mono">
                                                    {profile.enrollment_ids.length} SAMPLES
                                                </span>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Metadata */}
                                    <div className="flex-1 space-y-3">
                                        <p className="text-sm text-zinc-600 dark:text-zinc-400 line-clamp-2 min-h-[40px] leading-relaxed">
                                            {typeof profile.metadata?.description === "string"
                                                ? profile.metadata.description
                                                : "No neural description available for this vector."}
                                        </p>

                                        <div className="flex flex-wrap gap-1.5">
                                            {typeof profile.metadata?.gender === "string" && (
                                                <span className="rounded-md bg-zinc-50 border border-zinc-100 px-2 py-1 text-[10px] font-bold uppercase text-zinc-400 dark:bg-zinc-800/50 dark:border-zinc-800">
                                                    {profile.metadata.gender}
                                                </span>
                                            )}
                                            {typeof profile.metadata?.language === "string" && (
                                                <span className="rounded-md bg-zinc-50 border border-zinc-100 px-2 py-1 text-[10px] font-bold uppercase text-zinc-400 dark:bg-zinc-800/50 dark:border-zinc-800">
                                                    {profile.metadata.language}
                                                </span>
                                            )}
                                        </div>
                                    </div>

                                    {/* Action Footer */}
                                    <div className="mt-6 flex items-center gap-2">
                                        {!isActive ? (
                                            <Button
                                                className="flex-1 font-bold rounded-xl h-10 bg-zinc-900 text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
                                                onClick={() => handleActivate(profile)}
                                            >
                                                Activate Node
                                            </Button>
                                        ) : (
                                            <Button
                                                variant="secondary"
                                                className="flex-1 font-bold rounded-xl h-10 bg-emerald-100 text-emerald-700 hover:bg-emerald-200 border-none opacity-100 dark:bg-emerald-900/30 dark:text-emerald-400"
                                                disabled
                                            >
                                                Active Node
                                            </Button>
                                        )}

                                        <DropdownMenu>
                                            <DropdownMenuTrigger asChild>
                                                <Button variant="ghost" size="icon" className="h-10 w-10 rounded-xl border border-zinc-200 hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-800">
                                                    <MoreVertical className="h-4 w-4 text-zinc-500" />
                                                </Button>
                                            </DropdownMenuTrigger>
                                            <DropdownMenuContent align="end" className="w-48 rounded-xl p-1.5">
                                                <DropdownMenuLabel className="text-[10px] font-black uppercase tracking-widest text-zinc-400 px-2">Node Controls</DropdownMenuLabel>
                                                <DropdownMenuSeparator />
                                                {isActive ? (
                                                    <DropdownMenuItem onSelect={handleDeactivate} className="rounded-lg font-medium cursor-pointer">
                                                        <Zap className="mr-2 h-4 w-4 text-emerald-500" /> Deactivate
                                                    </DropdownMenuItem>
                                                ) : (
                                                    <DropdownMenuItem onSelect={() => handleActivate(profile)} className="rounded-lg font-medium cursor-pointer">
                                                        <Zap className="mr-2 h-4 w-4" /> Activate
                                                    </DropdownMenuItem>
                                                )}
                                                <DropdownMenuItem
                                                    onSelect={() => void handleToggleVisibility(profile)}
                                                    disabled={togglingId === profile.id}
                                                    className="rounded-lg font-medium cursor-pointer"
                                                >
                                                    {profile.is_public ? (
                                                        <><EyeOff className="mr-2 h-4 w-4" /> Make Private</>
                                                    ) : (
                                                        <><Share2 className="mr-2 h-4 w-4" /> Publish</>
                                                    )}
                                                </DropdownMenuItem>

                                                <DropdownMenuSeparator />

                                                <DropdownMenuItem
                                                    onSelect={() => navigate(`/voice/profile/${profile.id}/edit`)}
                                                    className="rounded-lg font-medium cursor-pointer"
                                                >
                                                    <Pencil className="mr-2 h-4 w-4" /> Edit Details
                                                </DropdownMenuItem>
                                                <DropdownMenuItem
                                                    className="text-red-500 focus:text-red-500 rounded-lg font-medium cursor-pointer focus:bg-red-50 dark:focus:bg-red-900/20"
                                                    onSelect={() => void handleDelete(profile.id)}
                                                >
                                                    <Trash2 className="mr-2 h-4 w-4" /> Delete Node
                                                </DropdownMenuItem>
                                            </DropdownMenuContent>
                                        </DropdownMenu>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </div>
        </div>
    );
}
