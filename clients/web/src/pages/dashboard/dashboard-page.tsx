import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  MessageSquare,
  Mic2,
  Zap,
  Clock,
  ArrowRight,
  Plus,
  Sparkles,
  Activity,
  Cpu,
  BarChart3,
  Settings,
  TrendingUp,
  Volume2,
  Brain,
  Radio,
  Shield,
  ChevronRight,
  Layers,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";
import { useChatStore } from "@/store/chat-store";
import { usePreferencesStore } from "@/store/preferences-store";
import type { Conversation } from "@/types/chat";

interface SystemHealthStatus {
  orchestrator: "online" | "degraded" | "offline";
  llmServer: "online" | "degraded" | "offline";
  ttsEngine: "online" | "degraded" | "offline";
  asrEngine: "online" | "degraded" | "offline";
}

function getGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 6) return "Good night";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const minutes = Math.floor(diff / 60_000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

function StatusDot({ status }: { status: "online" | "degraded" | "offline" }): JSX.Element {
  const colors = {
    online: "bg-emerald-500 shadow-emerald-500/50",
    degraded: "bg-amber-500 shadow-amber-500/50",
    offline: "bg-red-500 shadow-red-500/50",
  };
  return <div className={`h-2 w-2 rounded-full shadow-lg ${colors[status]} animate-pulse`} />;
}

export default function DashboardPage(): JSX.Element {
  const navigate = useNavigate();
  const userName = useAuthStore((s) => s.session?.user.email?.split("@")[0] ?? "User");
  const conversations = useChatStore((s) => s.conversations);
  const orderedIds = useChatStore((s) => s.orderedConversationIds);
  const createConversation = useChatStore((s) => s.createConversation);
  const voiceProfileId = usePreferencesStore((s) => s.voice.voiceProfileId);
  const voiceName = usePreferencesStore((s) => s.voice.voiceName);

  const [health, setHealth] = useState<SystemHealthStatus>({
    orchestrator: "online",
    llmServer: "online",
    ttsEngine: "online",
    asrEngine: "online",
  });
  const [healthLoading, setHealthLoading] = useState(true);

  const recentConversations = useMemo<Conversation[]>(() => {
    return orderedIds
      .map((id) => conversations[id])
      .filter(Boolean)
      .slice(0, 5);
  }, [orderedIds, conversations]);

  const stats = useMemo(() => {
    const allConvos = Object.values(conversations);
    const totalMessages = allConvos.reduce((sum, c) => sum + (c?.messages?.length ?? 0), 0);
    const today = new Date().toDateString();
    const todayCount = allConvos.filter(
      (c) => c && new Date(c.updatedAt).toDateString() === today
    ).length;

    return {
      totalConversations: allConvos.length,
      totalMessages,
      todayConversations: todayCount,
      avgMessagesPerConvo: allConvos.length > 0 ? Math.round(totalMessages / allConvos.length) : 0,
    };
  }, [conversations]);

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const res = await fetch("/health/live");
        if (res.ok) {
          setHealth((prev) => ({ ...prev, orchestrator: "online" }));
        } else {
          setHealth((prev) => ({ ...prev, orchestrator: "degraded" }));
        }
      } catch {
        setHealth((prev) => ({ ...prev, orchestrator: "offline" }));
      }

      try {
        const res = await fetch("http://localhost:8001/health/live");
        if (res.ok) {
          setHealth((prev) => ({ ...prev, llmServer: "online" }));
        } else {
          setHealth((prev) => ({ ...prev, llmServer: "degraded" }));
        }
      } catch {
        setHealth((prev) => ({ ...prev, llmServer: "offline" }));
      }

      setHealthLoading(false);
    };
    void checkHealth();
  }, []);

  const handleNewChat = useCallback(() => {
    const id = createConversation();
    navigate(`/chat/${id}`);
  }, [createConversation, navigate]);

  return (
    <section className="flex h-full w-full flex-col overflow-auto bg-zinc-50 dark:bg-zinc-950">
      {/* Hero */}
      <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-10 dark:border-zinc-800/50 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-80 w-80 rounded-full bg-brand/5 blur-3xl" />
        <div className="pointer-events-none absolute -left-10 bottom-0 h-40 w-40 rounded-full bg-purple-500/5 blur-2xl" />

        <div className="relative z-10 mx-auto max-w-6xl">
          <div className="mb-3 flex items-center gap-2">
            <div className="flex items-center gap-1.5 rounded-full bg-emerald-500/10 px-2.5 py-1">
              <Activity className="h-3 w-3 text-emerald-500" />
              <span className="text-[10px] font-black uppercase tracking-widest text-emerald-600">
                System Active
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded-full bg-zinc-100 px-2.5 py-1 dark:bg-zinc-800">
              <Clock className="h-3 w-3 text-zinc-400" />
              <span className="text-[10px] font-bold text-zinc-500">
                {new Date().toLocaleDateString("en-US", {
                  weekday: "long",
                  month: "short",
                  day: "numeric",
                })}
              </span>
            </div>
          </div>

          <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            {getGreeting()},{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              {userName}
            </span>
          </h1>
          <p className="mt-2 max-w-xl text-lg text-zinc-500">
            Your neural workspace is ready. Start a conversation or review your recent activity.
          </p>
        </div>
      </div>

      <div className="mx-auto w-full max-w-6xl space-y-8 p-8">
        {/* Quick Actions */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <button
            onClick={handleNewChat}
            className="group relative flex items-center gap-4 overflow-hidden rounded-2xl border-2 border-dashed border-brand/30 bg-brand/5 p-5 transition-all hover:border-brand hover:bg-brand/10 hover:shadow-lg hover:shadow-brand/5"
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand text-white shadow-lg shadow-brand/30 transition-transform group-hover:scale-110">
              <Plus className="h-6 w-6" />
            </div>
            <div className="text-left">
              <p className="text-sm font-black text-zinc-900 dark:text-zinc-100">New Chat</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                Start conversation
              </p>
            </div>
            <ChevronRight className="ml-auto h-4 w-4 text-brand opacity-0 transition-opacity group-hover:opacity-100" />
          </button>

          <button
            onClick={() => navigate("/voice/marketplace")}
            className="group flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-5 transition-all hover:border-purple-300 hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-purple-700"
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-purple-500/10 text-purple-500 transition-transform group-hover:scale-110">
              <Sparkles className="h-6 w-6" />
            </div>
            <div className="text-left">
              <p className="text-sm font-black text-zinc-900 dark:text-zinc-100">Voice Lab</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                Browse voices
              </p>
            </div>
          </button>

          <button
            onClick={() => navigate("/analytics")}
            className="group flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-5 transition-all hover:border-blue-300 hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-blue-700"
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-500/10 text-blue-500 transition-transform group-hover:scale-110">
              <BarChart3 className="h-6 w-6" />
            </div>
            <div className="text-left">
              <p className="text-sm font-black text-zinc-900 dark:text-zinc-100">Analytics</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                View insights
              </p>
            </div>
          </button>

          <button
            onClick={() => navigate("/settings")}
            className="group flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-5 transition-all hover:border-zinc-400 hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-600"
          >
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-100 text-zinc-500 transition-transform group-hover:scale-110 dark:bg-zinc-800">
              <Settings className="h-6 w-6" />
            </div>
            <div className="text-left">
              <p className="text-sm font-black text-zinc-900 dark:text-zinc-100">Settings</p>
              <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                Configure
              </p>
            </div>
          </button>
        </div>

        {/* Stats Cards */}
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={MessageSquare}
            label="Total Dialogues"
            value={stats.totalConversations}
            accent="blue"
          />
          <StatCard
            icon={Zap}
            label="Total Messages"
            value={stats.totalMessages}
            accent="purple"
          />
          <StatCard
            icon={TrendingUp}
            label="Today's Sessions"
            value={stats.todayConversations}
            accent="emerald"
          />
          <StatCard
            icon={Layers}
            label="Avg Msg/Thread"
            value={stats.avgMessagesPerConvo}
            accent="orange"
          />
        </div>

        <div className="grid gap-8 lg:grid-cols-3">
          {/* Recent Conversations */}
          <div className="lg:col-span-2 rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            <div className="mb-6 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-100 text-zinc-500 dark:bg-zinc-800">
                  <Clock className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">
                    Recent Threads
                  </h2>
                  <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                    Continue where you left off
                  </p>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                className="text-xs font-bold uppercase tracking-wider text-zinc-400 hover:text-brand"
                onClick={() => navigate("/chat")}
              >
                View All <ArrowRight className="ml-1 h-3 w-3" />
              </Button>
            </div>

            {recentConversations.length > 0 ? (
              <div className="space-y-2">
                {recentConversations.map((convo) => (
                  <button
                    key={convo.id}
                    onClick={() => navigate(`/chat/${convo.id}`)}
                    className="group flex w-full items-center gap-4 rounded-2xl border border-transparent p-4 text-left transition-all hover:border-zinc-200 hover:bg-zinc-50 dark:hover:border-zinc-700 dark:hover:bg-zinc-800/50"
                  >
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand transition-colors group-hover:bg-brand group-hover:text-white">
                      <MessageSquare className="h-4 w-4" />
                    </div>
                    <div className="flex-1 overflow-hidden">
                      <p className="truncate text-sm font-bold text-zinc-900 dark:text-zinc-100">
                        {convo.title || "Untitled conversation"}
                      </p>
                      <p className="text-[10px] font-bold uppercase tracking-widest text-zinc-400">
                        {convo.messages.length} messages • {timeAgo(convo.updatedAt)}
                      </p>
                    </div>
                    <ArrowRight className="h-4 w-4 text-zinc-300 opacity-0 transition-opacity group-hover:opacity-100" />
                  </button>
                ))}
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-16 opacity-50">
                <Brain className="mb-3 h-12 w-12" />
                <p className="text-sm font-bold">No conversations yet</p>
                <p className="text-xs text-zinc-400">Start your first neural dialogue</p>
              </div>
            )}
          </div>

          {/* Right Panel */}
          <div className="flex flex-col gap-6">
            {/* System Health */}
            <div className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-5 flex items-center gap-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800">
                  <Radio className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  System Health
                </h3>
              </div>

              <div className="space-y-3">
                <HealthRow label="Orchestrator" status={health.orchestrator} loading={healthLoading} />
                <HealthRow label="LLM Engine" status={health.llmServer} loading={healthLoading} />
                <HealthRow label="TTS Service" status={health.ttsEngine} loading={healthLoading} />
                <HealthRow label="ASR Service" status={health.asrEngine} loading={healthLoading} />
              </div>
            </div>

            {/* Active Voice */}
            <div className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-5 flex items-center gap-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800">
                  <Volume2 className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  Active Voice
                </h3>
              </div>

              {voiceProfileId ? (
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500 text-white shadow-lg shadow-emerald-500/20">
                      <Mic2 className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                        {voiceName || "Custom Voice"}
                      </p>
                      <p className="flex items-center gap-1 text-[10px] font-bold text-emerald-600">
                        <Activity className="h-2.5 w-2.5" /> Neural synthesis active
                      </p>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center py-6 text-center opacity-50">
                  <Mic2 className="mb-2 h-8 w-8" />
                  <p className="text-xs font-bold">No voice active</p>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="mt-2 text-xs text-brand"
                    onClick={() => navigate("/voice/marketplace")}
                  >
                    Browse voices
                  </Button>
                </div>
              )}
            </div>

            {/* Model Info */}
            <div className="rounded-3xl border border-brand/10 bg-gradient-to-br from-brand/5 to-purple-500/5 p-6 relative overflow-hidden">
              <div className="pointer-events-none absolute -right-4 -top-4 h-20 w-20 rounded-full bg-brand/10 blur-xl" />
              <div className="relative z-10 flex items-center gap-3 mb-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-white shadow-lg shadow-brand/20">
                  <Cpu className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  Active Model
                </h3>
              </div>
              <p className="relative z-10 font-mono text-lg font-black tracking-tight text-brand">
                personaplex-7b-v1
              </p>
              <p className="relative z-10 mt-1 text-xs text-zinc-500">
                7B parameter · Speech-to-speech · Full duplex · NVIDIA Moshi architecture
              </p>
              <div className="relative z-10 mt-3 flex items-center gap-2">
                <Shield className="h-3 w-3 text-emerald-500" />
                <span className="text-[10px] font-bold text-emerald-600 uppercase tracking-wider">
                  Commercial License
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ---------- Sub-components ---------- */

function StatCard({
  icon: Icon,
  label,
  value,
  accent,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: number;
  accent: "blue" | "purple" | "emerald" | "orange";
}): JSX.Element {
  const accentMap = {
    blue: { bg: "bg-blue-500/10", text: "text-blue-500" },
    purple: { bg: "bg-purple-500/10", text: "text-purple-500" },
    emerald: { bg: "bg-emerald-500/10", text: "text-emerald-500" },
    orange: { bg: "bg-orange-500/10", text: "text-orange-500" },
  };
  const a = accentMap[accent];

  return (
    <div className="group rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm transition-all hover:shadow-lg hover:border-brand/20 dark:border-zinc-800 dark:bg-zinc-900">
      <div className={`mb-4 flex h-12 w-12 items-center justify-center rounded-2xl transition-transform group-hover:scale-110 duration-300 ${a.bg} ${a.text}`}>
        <Icon className="h-6 w-6" />
      </div>
      <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400 mb-1">
        {label}
      </p>
      <p className="text-3xl font-black tracking-tighter text-zinc-900 tabular-nums dark:text-zinc-100">
        {value.toLocaleString()}
      </p>
    </div>
  );
}

function HealthRow({
  label,
  status,
  loading,
}: {
  label: string;
  status: "online" | "degraded" | "offline";
  loading: boolean;
}): JSX.Element {
  const statusLabels = {
    online: "Operational",
    degraded: "Degraded",
    offline: "Offline",
  };
  const statusColors = {
    online: "text-emerald-600",
    degraded: "text-amber-600",
    offline: "text-red-600",
  };

  return (
    <div className="flex items-center justify-between rounded-xl bg-zinc-50 px-4 py-3 dark:bg-zinc-800/50">
      <span className="text-xs font-bold text-zinc-700 dark:text-zinc-300">{label}</span>
      {loading ? (
        <div className="h-2 w-16 animate-pulse rounded-full bg-zinc-200 dark:bg-zinc-700" />
      ) : (
        <div className="flex items-center gap-2">
          <StatusDot status={status} />
          <span className={`text-[10px] font-black uppercase tracking-wider ${statusColors[status]}`}>
            {statusLabels[status]}
          </span>
        </div>
      )}
    </div>
  );
}
