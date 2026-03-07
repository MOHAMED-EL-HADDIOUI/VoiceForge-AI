import React, { useEffect, useState } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import toast from "react-hot-toast";
import {
    Mic2,
    Save,
    ChevronLeft,
    Globe,
    Lock,
    Loader2,
    Info,
    Trash2
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
    getVoiceProfile,
    updateVoiceProfile,
    deleteVoiceProfile
} from "@/services/api/voice-profiles";
import type { VoiceProfile } from "@/types/voice";

export default function EditProfilePage(): JSX.Element {
    const { profileId } = useParams();
    const navigate = useNavigate();
    const [profile, setProfile] = useState<VoiceProfile | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isSaving, setIsSaving] = useState(false);
    const [isDeleting, setIsDeleting] = useState(false);

    // Form state
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [gender, setGender] = useState("");
    const [language, setLanguage] = useState("");
    const [isPublic, setIsPublic] = useState(false);

    useEffect(() => {
        if (!profileId) return;

        const load = async () => {
            try {
                const data = await getVoiceProfile(profileId);
                setProfile(data);
                setName(data.name);
                setDescription(typeof data.metadata?.description === "string" ? data.metadata.description : "");
                setGender(typeof data.metadata?.gender === "string" ? data.metadata.gender : "");
                setLanguage(typeof data.metadata?.language === "string" ? data.metadata.language : "");
                setIsPublic(data.is_public);
            } catch {
                toast.error("Failed to load voice profile");
                navigate("/voice/my-profiles");
            } finally {
                setIsLoading(false);
            }
        };
        void load();
    }, [profileId, navigate]);

    const handleSave = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!profileId) return;

        setIsSaving(true);
        try {
            await updateVoiceProfile(profileId, {
                name,
                is_public: isPublic,
                metadata: {
                    ...profile?.metadata,
                    description,
                    gender,
                    language
                }
            });
            toast.success("Profile updated successfully");
            navigate(`/voice/my-profiles`);
        } catch {
            toast.error("Failed to update profile");
        } finally {
            setIsSaving(false);
        }
    };

    const handleDelete = async () => {
        if (!profileId) return;
        if (!confirm("Are you sure you want to delete this voice profile? This cannot be undone.")) {
            return;
        }

        setIsDeleting(true);
        try {
            await deleteVoiceProfile(profileId);
            toast.success("Voice profile deleted");
            navigate("/voice/my-profiles");
        } catch {
            toast.error("Failed to delete voice profile");
        } finally {
            setIsDeleting(false);
        }
    };

    if (isLoading) {
        return (
            <div className="flex h-full items-center justify-center bg-zinc-50 dark:bg-zinc-950">
                <Loader2 className="h-8 w-8 animate-spin text-brand" />
            </div>
        );
    }

    return (
        <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
            <div className="mx-auto w-full max-w-3xl px-6 py-12">
                {/* Navigation */}
                <Link
                    to="/voice/my-profiles"
                    className="group mb-8 inline-flex items-center gap-2 text-sm font-semibold text-zinc-500 transition-colors hover:text-brand"
                >
                    <ChevronLeft className="h-4 w-4 transition-transform group-hover:-translate-x-1" />
                    Back to My Voices
                </Link>

                <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10">
                    <div>
                        <h1 className="text-3xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
                            Edit <span className="text-brand">Voice Profile</span>
                        </h1>
                        <p className="mt-1 text-zinc-500">Refine the metadata and visibility settings for your AI voice.</p>
                    </div>
                    <Button
                        variant="destructive"
                        size="sm"
                        className="font-bold h-10"
                        onClick={handleDelete}
                        disabled={isDeleting}
                    >
                        {isDeleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4 mr-2" />}
                        Delete Profile
                    </Button>
                </div>

                <form onSubmit={handleSave} className="space-y-8">
                    {/* Basic Info */}
                    <article className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
                        <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 mb-6 flex items-center gap-2">
                            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-brand/10 text-brand text-xs">01</span>
                            Basic Identity
                        </h2>

                        <div className="space-y-4">
                            <div className="space-y-1.5">
                                <label className="text-xs font-black uppercase tracking-widest text-zinc-400">Profile Name</label>
                                <Input
                                    value={name}
                                    onChange={e => setName(e.target.value)}
                                    placeholder="Enter a descriptive name"
                                    className="h-12 bg-zinc-50 dark:bg-zinc-800 border-zinc-200 dark:border-zinc-700 font-medium"
                                    required
                                />
                            </div>

                            <div className="space-y-1.5">
                                <label className="text-xs font-black uppercase tracking-widest text-zinc-400">Description</label>
                                <Textarea
                                    value={description}
                                    onChange={e => setDescription(e.target.value)}
                                    placeholder="Describe the characteristics and intended use cases for this voice..."
                                    className="min-h-[120px] bg-zinc-50 dark:bg-zinc-800 border-zinc-200 dark:border-zinc-700 resize-none leading-relaxed"
                                />
                            </div>
                        </div>
                    </article>

                    {/* Characteristics */}
                    <article className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
                        <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 mb-6 flex items-center gap-2">
                            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-purple-500/10 text-purple-500 text-xs">02</span>
                            Voice Characteristics
                        </h2>

                        <div className="grid gap-6 sm:grid-cols-2">
                            <div className="space-y-1.5">
                                <label className="text-xs font-black uppercase tracking-widest text-zinc-400">Primary Language</label>
                                <Input
                                    value={language}
                                    onChange={e => setLanguage(e.target.value)}
                                    placeholder="e.g. English, Spanish, Japanese"
                                    className="h-12 bg-zinc-50 dark:bg-zinc-800 border-zinc-200 dark:border-zinc-700"
                                />
                            </div>
                            <div className="space-y-1.5">
                                <label className="text-xs font-black uppercase tracking-widest text-zinc-400">Apparent Gender</label>
                                <Input
                                    value={gender}
                                    onChange={e => setGender(e.target.value)}
                                    placeholder="e.g. Neutral, Female, Male"
                                    className="h-12 bg-zinc-50 dark:bg-zinc-800 border-zinc-200 dark:border-zinc-700"
                                />
                            </div>
                        </div>
                    </article>

                    {/* Marketplace Settings */}
                    <article className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900 overflow-hidden relative">
                        <div className="absolute top-0 right-0 p-6 opacity-10">
                            <Globe className="h-16 w-16" />
                        </div>

                        <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 mb-6 flex items-center gap-2">
                            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-emerald-500/10 text-emerald-500 text-xs">03</span>
                            Marketplace & Visibility
                        </h2>

                        <div className="flex flex-col sm:flex-row items-center justify-between p-4 rounded-xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-100 dark:border-zinc-700 gap-4">
                            <div className="flex gap-4">
                                <div className={["flex h-12 w-12 items-center justify-center rounded-xl shrink-0 shadow-sm", isPublic ? "bg-emerald-500 text-white" : "bg-zinc-200 text-zinc-500 dark:bg-zinc-700"].join(" ")}>
                                    {isPublic ? <Globe className="h-6 w-6" /> : <Lock className="h-6 w-6" />}
                                </div>
                                <div>
                                    <p className="font-bold text-zinc-900 dark:text-zinc-100">
                                        {isPublic ? "Public Profile" : "Private Profile"}
                                    </p>
                                    <p className="text-xs text-zinc-500 leading-relaxed max-w-xs">
                                        {isPublic
                                            ? "Everyone can discover and use this voice in the Marketplace."
                                            : "Only you can see and use this voice for your own interactions."
                                        }
                                    </p>
                                </div>
                            </div>
                            <Button
                                type="button"
                                variant="secondary"
                                onClick={() => setIsPublic(!isPublic)}
                                className="font-bold whitespace-nowrap"
                            >
                                {isPublic ? "Switch to Private" : "Make Public"}
                            </Button>
                        </div>

                        {isPublic && (
                            <div className="mt-4 flex items-start gap-2 p-3 rounded-lg bg-emerald-50 border border-emerald-100 dark:bg-emerald-900/10 dark:border-emerald-800/30">
                                <Info className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                                <p className="text-[11px] text-emerald-700 dark:text-emerald-400">
                                    Publishing your voice makes it available to the global VoiceForge community. Ensure you have the rights to use the underlying audio samples.
                                </p>
                            </div>
                        )}
                    </article>

                    {/* Stats Info */}
                    <div className="flex items-center gap-6 p-6 rounded-2xl bg-zinc-900 text-white dark:bg-zinc-800">
                        <div className="flex items-center gap-3">
                            <Mic2 className="h-5 w-5 text-brand" />
                            <div>
                                <p className="text-[10px] font-black uppercase tracking-tighter text-zinc-400">Included Samples</p>
                                <p className="text-lg font-black">{profile?.enrollment_ids?.length || 0}</p>
                            </div>
                        </div>
                        <div className="h-8 w-px bg-zinc-700" />
                        <div>
                            <p className="text-[10px] font-black uppercase tracking-tighter text-zinc-400">Created</p>
                            <p className="text-sm font-bold opacity-80">{profile && profile.created_at ? new Date(profile.created_at).toLocaleDateString() : "-"}</p>
                        </div>
                    </div>

                    {/* Form Actions */}
                    <div className="flex items-center justify-end gap-3 pt-4 border-t border-zinc-200 dark:border-zinc-800">
                        <Link to="/voice/my-profiles">
                            <Button variant="ghost" className="font-bold">Cancel</Button>
                        </Link>
                        <Button
                            type="submit"
                            className="bg-brand hover:bg-brand/90 font-bold px-8 h-12 shadow-lg shadow-brand/20"
                            disabled={isSaving}
                        >
                            {isSaving ? (
                                <>
                                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                    Saving Changes...
                                </>
                            ) : (
                                <>
                                    <Save className="mr-2 h-4 w-4" />
                                    Save Profile Details
                                </>
                            )}
                        </Button>
                    </div>
                </form>
            </div>
        </div>
    );
}
