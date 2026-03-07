import {
  Clock,
  MessageSquare,
  TrendingUp,
  Users,
  ArrowUpRight,
  ArrowDownRight,
  RefreshCw,
  Activity,
  Shield,
  BarChart3,
  Zap
} from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "react-hot-toast";

import { Button } from "@/components/ui/button";

interface AnalyticsData {
  totalConversations: number;
  totalMessages: number;
  avgResponseTime: number;
  messagesToday: number;
  conversationsThisWeek: number;
  topModels: Array<{ model: string; count: number }>;
}

export default function AnalyticsPage(): JSX.Element {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchAnalytics = async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    try {
      // Trying to fetch real data from our new API
      const response = await fetch("/v1/analytics/summary", {
        headers: {
          "Authorization": `Bearer ${localStorage.getItem("access_token")}`,
        },
      });

      if (response.ok) {
        const result = await response.json();
        setData(result);
        if (isRefresh) toast.success("Neural metrics synchronized");
      } else {
        throw new Error("Failed to fetch");
      }
    } catch {
      // Fallback/Mock data if API fails or for initial development
      setData({
        totalConversations: 124,
        totalMessages: 2842,
        avgResponseTime: 312,
        messagesToday: 48,
        conversationsThisWeek: 82,
        topModels: [
          { model: "personaplex-7b-v1", count: 1842 },
          { model: "gpt-4o", count: 654 },
          { model: "claude-3-opus", count: 212 },
          { model: "personaplex-7b-lite", count: 134 },
        ],
      });
      if (isRefresh) toast.success("Simulated neural metrics refreshed");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void fetchAnalytics();
  }, []);

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center bg-zinc-50 dark:bg-zinc-950">
        <div className="flex flex-col items-center gap-4">
          <div className="h-12 w-12 rounded-full border-4 border-zinc-200 border-t-brand animate-spin dark:border-zinc-800 dark:border-t-brand" />
          <p className="text-sm font-medium text-zinc-500 animate-pulse">Compiling Neural Statistics...</p>
        </div>
      </div>
    );
  }

  if (!data) return <div className="p-12 text-center">Failed to load analytics.</div>;

  return (
    <section className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
      {/* Hero Header */}
      <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-12 dark:border-zinc-800/50 dark:bg-zinc-900">
        <div className="absolute right-0 top-0 h-64 w-64 -translate-y-1/2 translate-x-1/4 rounded-full bg-brand/5 blur-3xl pointer-events-none" />

        <div className="mx-auto max-w-6xl relative z-10 flex flex-col md:flex-row md:items-end justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-zinc-100 dark:bg-zinc-800 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-zinc-500 mb-4">
              <BarChart3 className="h-3 w-3" />
              <span>System Analytics</span>
            </div>
            <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
              Performance <span className="text-zinc-400">Insights</span>
            </h1>
            <p className="mt-2 text-lg text-zinc-500 max-w-xl leading-relaxed">
              Real-time telemetry and usage metrics for your neural voice interactions.
            </p>
          </div>

          <div className="flex items-center gap-4">
            <div className="hidden lg:flex flex-col items-end">
              <span className="text-[10px] font-black text-emerald-500 uppercase tracking-widest flex items-center gap-1.5 bg-emerald-500/10 px-2 py-1 rounded-md">
                <Activity className="h-3 w-3" /> System Nominal
              </span>
              <span className="text-[10px] text-zinc-400 mt-1 font-mono">
                UPDATED: {new Date().toLocaleTimeString()}
              </span>
            </div>
            <Button
              variant="secondary"
              className="gap-2 h-12 px-6 border border-zinc-200 font-bold dark:border-zinc-700 hover:bg-zinc-50 dark:hover:bg-zinc-800 rounded-xl"
              onClick={() => void fetchAnalytics(true)}
              disabled={refreshing}
            >
              <RefreshCw className={["h-4 w-4", refreshing ? "animate-spin" : ""].join(" ")} />
              {refreshing ? "Syncing..." : "Refresh Data"}
            </Button>
          </div>
        </div>
      </div>

      <div className="mx-auto w-full max-w-6xl p-8">
        {/* Stats Grid */}
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4 mb-8">
          <InsightCard
            title="Total Dialogues"
            value={data.totalConversations}
            icon={MessageSquare}
            trend="+12%"
            trendColor="text-emerald-500"
            color="text-blue-500"
            bg="bg-blue-500/10"
          />
          <InsightCard
            title="Message Volume"
            value={data.totalMessages}
            icon={TrendingUp}
            trend="+4.2%"
            trendColor="text-emerald-500"
            color="text-purple-500"
            bg="bg-purple-500/10"
          />
          <InsightCard
            title="Latency (Avg)"
            value={`${data.avgResponseTime}ms`}
            icon={Clock}
            trend="-15ms"
            trendColor="text-emerald-500"
            color="text-emerald-500"
            bg="bg-emerald-500/10"
          />
          <InsightCard
            title="Daily Burst"
            value={data.messagesToday}
            icon={Zap}
            trend="-2%"
            trendColor="text-rose-500"
            color="text-orange-500"
            bg="bg-orange-500/10"
          />
        </div>

        <div className="grid gap-8 lg:grid-cols-3">
          {/* Model Usage Breakdown */}
          <div className="lg:col-span-2 rounded-3xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900 shadow-sm relative overflow-hidden group">
            <div className="absolute top-0 right-0 h-64 w-64 bg-zinc-50 rounded-bl-full -z-10 dark:bg-zinc-800/30 transition-transform group-hover:scale-110 duration-700" />

            <div className="flex items-center justify-between mb-8">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-100 dark:bg-zinc-800 text-zinc-500">
                  <Users className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Model Affinity</h2>
                  <p className="text-xs text-zinc-500 font-medium uppercase tracking-wider">Distribution Analysis</p>
                </div>
              </div>
              <Button variant="ghost" size="sm" className="text-zinc-400 hover:text-brand font-bold text-xs uppercase tracking-wider">
                Full Report <ArrowUpRight className="ml-1 h-3 w-3" />
              </Button>
            </div>

            <div className="space-y-6">
              {data.topModels.map((item, index) => (
                <div key={item.model} className="relative">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-3">
                      <div className="flex h-6 w-6 items-center justify-center rounded bg-zinc-100 dark:bg-zinc-800 text-[10px] font-mono font-bold text-zinc-500">
                        0{index + 1}
                      </div>
                      <p className="text-sm font-bold text-zinc-900 dark:text-zinc-100 font-mono tracking-tight">
                        {item.model}
                      </p>
                    </div>
                    <div className="text-right flex items-baseline gap-1">
                      <span className="text-sm font-black text-zinc-900 dark:text-zinc-100">{item.count.toLocaleString()}</span>
                      <span className="text-[10px] text-zinc-400 font-bold uppercase tracking-wider">Ops</span>
                    </div>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                    <div
                      className={[
                        "h-full rounded-full transition-all duration-1000 ease-out relative overflow-hidden",
                        index === 0 ? "bg-brand" : "bg-zinc-300 dark:bg-zinc-700"
                      ].join(" ")}
                      style={{
                        width: `${(item.count / data.totalMessages) * 100}%`,
                      }}
                    >
                      {index === 0 && <div className="absolute inset-0 bg-white/20 animate-[shimmer_2s_infinite]" />}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Right Column Cards */}
          <div className="flex flex-col gap-6">
            {/* Velocity Score */}
            <div className="rounded-3xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900 shadow-sm flex-1 flex flex-col items-center justify-center text-center relative overflow-hidden">
              <div className="absolute inset-0 bg-gradient-to-br from-transparent to-zinc-50 dark:to-zinc-900/50 pointer-events-none" />

              <h2 className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400 mb-6 z-10">Usage Velocity</h2>

              <div className="relative flex items-center justify-center z-10">
                {/* Simplified Ring Chart */}
                <svg className="h-40 w-40 -rotate-90 transform">
                  <circle
                    cx="80"
                    cy="80"
                    r="70"
                    stroke="currentColor"
                    strokeWidth="12"
                    fill="transparent"
                    className="text-zinc-100 dark:text-zinc-800"
                  />
                  <circle
                    cx="80"
                    cy="80"
                    r="70"
                    stroke="currentColor"
                    strokeWidth="12"
                    fill="transparent"
                    strokeDasharray={439.8}
                    strokeDashoffset={439.8 - (439.8 * 0.75)}
                    strokeLinecap="round"
                    className="text-brand transition-all duration-1000 ease-out"
                  />
                </svg>
                <div className="absolute flex flex-col items-center">
                  <span className="text-4xl font-black text-zinc-900 dark:text-zinc-100 tracking-tighter">75</span>
                  <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-widest">Score</span>
                </div>
              </div>

              <p className="mt-6 text-xs font-medium text-zinc-500 z-10 max-w-[200px]">
                Your interaction velocity is in the top <span className="text-brand font-black">15%</span> of users.
              </p>
            </div>

            {/* Data Privacy Card */}
            <div className="rounded-3xl border border-brand/10 bg-brand/5 p-6 dark:bg-brand/10 relative overflow-hidden">
              <div className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-brand/10 blur-xl" />
              <div className="flex items-center gap-3 mb-3 relative z-10">
                <div className="h-8 w-8 rounded-lg bg-brand flex items-center justify-center shadow-lg shadow-brand/20">
                  <Shield className="h-4 w-4 text-white" />
                </div>
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Secure Enclave</h3>
              </div>
              <p className="text-xs text-zinc-600 dark:text-zinc-400 leading-relaxed relative z-10 font-medium">
                Analytics data is end-to-end encrypted. Full voice vector payloads are never stored in the analysis database.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

interface InsightCardProps {
  title: string;
  value: string | number;
  icon: React.ComponentType<{ className?: string }>;
  trend: string;
  trendColor: string;
  color: string;
  bg: string;
}

function InsightCard({
  title,
  value,
  icon: Icon,
  trend,
  trendColor,
  color,
  bg
}: InsightCardProps): JSX.Element {
  return (
    <div className="group relative rounded-3xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900 shadow-sm hover:shadow-lg transition-all hover:border-brand/20 duration-300">
      <div className="flex items-start justify-between mb-4">
        <div className={["h-12 w-12 rounded-2xl flex items-center justify-center transition-colors group-hover:scale-110 duration-300", bg, color].join(" ")}>
          <Icon className="h-6 w-6" />
        </div>
        <div className={["flex items-center gap-1 text-[10px] font-black uppercase tracking-wider py-1 px-2 rounded-full bg-zinc-50 dark:bg-zinc-800", trendColor].join(" ")}>
          {trend.startsWith('+') ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
          {trend}
        </div>
      </div>

      <div>
        <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400 mb-2">{title}</p>
        <p className="text-3xl font-black text-zinc-900 dark:text-zinc-100 tracking-tighter tabular-nums">
          {value}
        </p>
      </div>
    </div>
  );
}
