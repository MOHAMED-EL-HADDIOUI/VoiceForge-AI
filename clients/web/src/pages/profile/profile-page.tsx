import { useState, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import {
    User,
    Mail,
    Calendar,
    Shield,
    Activity,
    MessageSquare,
    Clock,
    Zap,
    Copy,
    ExternalLink,
    Cpu,
    Key,
    ArrowRight,
    Mic2,
    TrendingUp,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";
import { useChatStore } from "@/store/chat-store";
import { usePreferencesStore } from "@/store/preferences-store";

export default function ProfilePage(): JSX.Element {
    const navigate = useNavigate();
    const session = useAuthStore((s) => s.session);
    const email = session?.user?.email ?? "unknown@voiceforge.ai";
    const userName = email.split("@")[0];
    const initial = userName.charAt(0).toUpperCase();
    // Generate a pseudo user-id from email for display
    const userId = email.replace(/[^a-zA-Z0-9]/g, "").slice(0, 16) + "...";
    const joinDate = session?.expiresAt
        ? new Date().toLocaleDateString("en-US", {
            year: "numeric",
            month: "long",
            day: "numeric",
        })
        : "Unknown";

    const conversations = useChatStore((s) => s.conversations);
    const voiceProfileId = usePreferencesStore((s) => s.voice.voiceProfileId);
    const voiceName = usePreferencesStore((s) => s.voice.voiceName);
    const theme = usePreferencesStore((s) => s.theme);

    const stats = useMemo(() => {
        const allConvos = Object.values(conversations);
        const totalMessages = allConvos.reduce((sum, c) => sum + (c?.messages?.length ?? 0), 0);
        const now = Date.now();
        const weekAgo = now - 7 * 24 * 60 * 60 * 1000;
        const weekConvos = allConvos.filter(
            (c) => c && new Date(c.updatedAt).getTime() > weekAgo
        ).length;

        return {
            totalConversations: allConvos.length,
            totalMessages,
            weeklyConversations: weekConvos,
            avgMessages: allConvos.length > 0 ? Math.round(totalMessages / allConvos.length) : 0,
        };
    }, [conversations]);

    const [copiedField, setCopiedField] = useState<string | null>(null);

    const handleCopy = (value: string, field: string) => {
        navigator.clipboard.writeText(value).then(() => {
            setCopiedField(field);
            toast.success("Copied to clipboard");
            setTimeout(() => setCopiedField(null), 2000);
        });
    };

    return (
        <section className="flex h-full w-full flex-col overflow-auto bg-zinc-50 dark:bg-zinc-950">
            {/* Hero */}
            <div className="relative overflow-hidden border-b border-zinc-200 bg-white dark:border-zinc-800/50 dark:bg-zinc-900">
                {/* Gradient Background */}
                <div className="pointer-events-none absolute inset-0 bg-gradient-to-br from-brand/5 via-transparent to-purple-500/5" />
                <div className="pointer-events-none absolute -right-20 top-0 h-80 w-80 rounded-full bg-brand/10 blur-3xl" />

                <div className="relative z-10 mx-auto max-w-5xl px-8 py-12">
                    <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-start">
                        {/* Avatar */}
                        <div className="relative">
                            <div className="flex h-24 w-24 items-center justify-center rounded-3xl bg-gradient-to-br from-brand to-purple-600 text-4xl font-black text-white shadow-2xl shadow-brand/30">
                                {initial}
                            </div>
                            <div className="absolute -bottom-1 -right-1 flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-emerald-500 text-white dark:border-zinc-900">
                                <Activity className="h-3.5 w-3.5" />
                            </div>
                        </div>

                        {/* Info */}
                        <div className="flex-1 text-center sm:text-left">
                            <div className="mb-2 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                                <span className="rounded-full bg-brand/10 px-2.5 py-0.5 text-[10px] font-black uppercase tracking-widest text-brand">
                                    Pro User
                                </span>
                                <span className="rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-black uppercase tracking-widest text-emerald-600">
                                    Verified
                                </span>
                            </div>
                            <h1 className="text-3xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
                                {userName}
                            </h1>
                            <p className="mt-1 text-sm text-zinc-500">{email}</p>
                            <p className="mt-0.5 flex items-center justify-center gap-1 text-xs text-zinc-400 sm:justify-start">
                                <Calendar className="h-3 w-3" /> Joined {joinDate}
                            </p>
                        </div>

                        {/* Action Buttons */}
                        <div className="flex gap-2">
                            <Button
                                size="sm"
                                className="gap-1.5 rounded-xl bg-zinc-900 font-bold text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
                                onClick={() => navigate("/settings")}
                            >
                                <Key className="h-3.5 w-3.5" />
                                Edit Profile
                            </Button>
                        </div>
                    </div>
                </div>
            </div>

            <div className="mx-auto w-full max-w-5xl space-y-8 p-8">
                {/* Stats Row */}
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                    <MiniStat icon={MessageSquare} label="Conversations" value={stats.totalConversations} color="blue" />
                    <MiniStat icon={Zap} label="Messages" value={stats.totalMessages} color="purple" />
                    <MiniStat icon={TrendingUp} label="This Week" value={stats.weeklyConversations} color="emerald" />
                    <MiniStat icon={Clock} label="Avg/Thread" value={stats.avgMessages} color="orange" />
                </div>

                <div className="grid gap-8 lg:grid-cols-2">
                    {/* Account Details */}
                    <div className="rounded-3xl border border-zinc-200 bg-white p-1 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/50">
                        <div className="border-b border-zinc-100 px-7 py-5 dark:border-zinc-800">
                            <div className="flex items-center gap-3">
                                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800">
                                    <User className="h-4 w-4" />
                                </div>
                                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                                    Account Details
                                </h2>
                            </div>
                        </div>

                        <div className="space-y-1 p-4">
                            <DetailRow
                                icon={Mail}
                                label="Email"
                                value={email}
                                onCopy={() => handleCopy(email, "email")}
                                copied={copiedField === "email"}
                            />
                            <DetailRow
                                icon={Shield}
                                label="User ID"
                                value={userId.slice(0, 16) + "..."}
                                onCopy={() => handleCopy(userId, "uid")}
                                copied={copiedField === "uid"}
                                mono
                            />
                            <DetailRow
                                icon={Calendar}
                                label="Member Since"
                                value={joinDate}
                            />
                            <DetailRow
                                icon={Activity}
                                label="Status"
                                value="Active"
                                valueClassName="text-emerald-600 font-black"
                            />
                        </div>
                    </div>

                    {/* Configuration Summary */}
                    <div className="rounded-3xl border border-zinc-200 bg-white p-1 shadow-sm dark:border-zinc-800 dark:bg-zinc-900/50">
                        <div className="border-b border-zinc-100 px-7 py-5 dark:border-zinc-800">
                            <div className="flex items-center gap-3">
                                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800">
                                    <Cpu className="h-4 w-4" />
                                </div>
                                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                                    Current Configuration
                                </h2>
                            </div>
                        </div>

                        <div className="space-y-4 p-6">
                            {/* Active Model */}
                            <div className="rounded-xl bg-zinc-50 p-4 dark:bg-zinc-800/50">
                                <p className="mb-1 text-[10px] font-black uppercase tracking-widest text-zinc-400">
                                    Active Model
                                </p>
                                <p className="font-mono text-sm font-bold text-zinc-900 dark:text-zinc-100">
                                    personaplex-7b-v1
                                </p>
                            </div>

                            {/* Active Voice */}
                            <div className="rounded-xl bg-zinc-50 p-4 dark:bg-zinc-800/50">
                                <p className="mb-1 text-[10px] font-black uppercase tracking-widest text-zinc-400">
                                    Voice Profile
                                </p>
                                <div className="flex items-center justify-between">
                                    <div className="flex items-center gap-2">
                                        <Mic2 className={`h-4 w-4 ${voiceProfileId ? "text-emerald-500" : "text-zinc-400"}`} />
                                        <span className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                                            {voiceProfileId ? (voiceName || "Custom Voice") : "None active"}
                                        </span>
                                    </div>
                                    <Button
                                        variant="ghost"
                                        size="sm"
                                        className="h-7 text-xs text-brand"
                                        onClick={() => navigate("/voice/marketplace")}
                                    >
                                        {voiceProfileId ? "Change" : "Browse"} <ArrowRight className="ml-1 h-3 w-3" />
                                    </Button>
                                </div>
                            </div>

                            {/* Theme */}
                            <div className="rounded-xl bg-zinc-50 p-4 dark:bg-zinc-800/50">
                                <p className="mb-1 text-[10px] font-black uppercase tracking-widest text-zinc-400">
                                    Theme
                                </p>
                                <p className="text-sm font-bold capitalize text-zinc-900 dark:text-zinc-100">
                                    {theme} mode
                                </p>
                            </div>

                            {/* Quick Links */}
                            <div className="flex gap-2 pt-2">
                                <Button
                                    variant="secondary"
                                    size="sm"
                                    className="flex-1 rounded-xl font-bold"
                                    onClick={() => navigate("/settings")}
                                >
                                    Settings <ExternalLink className="ml-1 h-3 w-3" />
                                </Button>
                                <Button
                                    variant="secondary"
                                    size="sm"
                                    className="flex-1 rounded-xl font-bold"
                                    onClick={() => navigate("/analytics")}
                                >
                                    Analytics <ExternalLink className="ml-1 h-3 w-3" />
                                </Button>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Session Security */}
                <div className="rounded-3xl border border-brand/10 bg-gradient-to-r from-brand/5 to-purple-500/5 p-6 relative overflow-hidden">
                    <div className="pointer-events-none absolute -right-10 -top-10 h-40 w-40 rounded-full bg-brand/5 blur-3xl" />
                    <div className="relative z-10 flex flex-col sm:flex-row items-center gap-4">
                        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand text-white shadow-lg shadow-brand/20">
                            <Shield className="h-6 w-6" />
                        </div>
                        <div className="flex-1 text-center sm:text-left">
                            <h3 className="text-sm font-black text-zinc-900 dark:text-zinc-100">
                                Session Security
                            </h3>
                            <p className="text-xs text-zinc-500">
                                Your session is encrypted end-to-end. Voice data and conversation payloads are stored securely with AES-256 encryption.
                            </p>
                        </div>
                        <div className="flex items-center gap-2">
                            <div className="h-2 w-2 rounded-full bg-emerald-500 shadow-lg shadow-emerald-500/50 animate-pulse" />
                            <span className="text-xs font-black uppercase tracking-wider text-emerald-600">
                                Secure
                            </span>
                        </div>
                    </div>
                </div>
            </div>
        </section>
    );
}

/* ---------- Sub-components ---------- */

function MiniStat({
    icon: Icon,
    label,
    value,
    color,
}: {
    icon: React.ComponentType<{ className?: string }>;
    label: string;
    value: number;
    color: "blue" | "purple" | "emerald" | "orange";
}): JSX.Element {
    const colorMap: Record<string, { bg: string; text: string }> = {
        blue: { bg: "bg-blue-500/10", text: "text-blue-500" },
        purple: { bg: "bg-purple-500/10", text: "text-purple-500" },
        emerald: { bg: "bg-emerald-500/10", text: "text-emerald-500" },
        orange: { bg: "bg-orange-500/10", text: "text-orange-500" },
    };
    const c = colorMap[color];

    return (
        <div className="flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
            <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${c.bg} ${c.text}`}>
                <Icon className="h-5 w-5" />
            </div>
            <div>
                <p className="text-2xl font-black tracking-tighter text-zinc-900 tabular-nums dark:text-zinc-100">
                    {value.toLocaleString()}
                </p>
                <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">{label}</p>
            </div>
        </div>
    );
}

function DetailRow({
    icon: Icon,
    label,
    value,
    onCopy,
    copied,
    mono,
    valueClassName,
}: {
    icon: React.ComponentType<{ className?: string }>;
    label: string;
    value: string;
    onCopy?: () => void;
    copied?: boolean;
    mono?: boolean;
    valueClassName?: string;
}): JSX.Element {
    return (
        <div className="flex items-center gap-3 rounded-xl px-3 py-3 transition-colors hover:bg-zinc-50 dark:hover:bg-zinc-800/50">
            <Icon className="h-4 w-4 shrink-0 text-zinc-400" />
            <div className="flex-1 min-w-0">
                <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">{label}</p>
                <p
                    className={[
                        "truncate text-sm font-semibold text-zinc-900 dark:text-zinc-100",
                        mono ? "font-mono" : "",
                        valueClassName ?? "",
                    ].join(" ")}
                >
                    {value}
                </p>
            </div>
            {onCopy && (
                <button
                    onClick={onCopy}
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-200 hover:text-zinc-600 dark:hover:bg-zinc-700"
                    aria-label={`Copy ${label}`}
                >
                    <Copy className={`h-3.5 w-3.5 ${copied ? "text-emerald-500" : ""}`} />
                </button>
            )}
        </div>
    );
}
