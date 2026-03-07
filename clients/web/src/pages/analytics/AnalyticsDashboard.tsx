import { useState, useEffect } from "react";
import {
  BarChart3,
  TrendingUp,
  Clock,
  DollarSign,
  MessageSquare,
  Mic,
  Volume2,
  Download,
} from "lucide-react";

import { Button } from "@/components/ui/button";

interface UsageStats {
  totalConversations: number;
  totalMessages: number;
  totalAudioMinutes: number;
  totalCost: number;
  averageLatency: number;
  conversationsByDay: Array<{ date: string; count: number }>;
  messagesByModel: Array<{ model: string; count: number }>;
  costByService: Array<{ service: string; cost: number }>;
}

export function AnalyticsDashboard() {
  const [stats, setStats] = useState<UsageStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [timeRange, setTimeRange] = useState<"7d" | "30d" | "90d">("7d");

  useEffect(() => {
    loadAnalytics();
  }, [timeRange]);

  const loadAnalytics = async () => {
    setIsLoading(true);
    try {
      // TODO: Replace with actual API call
      // const response = await fetch(`/v1/analytics?range=${timeRange}`);
      // const data = await response.json();
      
      // Mock data for now
      const mockStats: UsageStats = {
        totalConversations: 142,
        totalMessages: 856,
        totalAudioMinutes: 234,
        totalCost: 12.45,
        averageLatency: 1250,
        conversationsByDay: [
          { date: "2026-02-26", count: 15 },
          { date: "2026-02-27", count: 22 },
          { date: "2026-02-28", count: 18 },
          { date: "2026-03-01", count: 25 },
          { date: "2026-03-02", count: 20 },
          { date: "2026-03-03", count: 23 },
          { date: "2026-03-04", count: 19 },
        ],
        messagesByModel: [
          { model: "gpt-4", count: 456 },
          { model: "gpt-3.5-turbo", count: 300 },
          { model: "personaplex-7b", count: 100 },
        ],
        costByService: [
          { service: "LLM", cost: 8.5 },
          { service: "TTS", cost: 2.3 },
          { service: "ASR", cost: 1.65 },
        ],
      };

      setStats(mockStats);
    } catch (error) {
      console.error("Failed to load analytics:", error);
    } finally {
      setIsLoading(false);
    }
  };

  const exportData = () => {
    if (!stats) return;

    const csvContent = [
      ["Metric", "Value"],
      ["Total Conversations", stats.totalConversations],
      ["Total Messages", stats.totalMessages],
      ["Total Audio Minutes", stats.totalAudioMinutes],
      ["Total Cost", `$${stats.totalCost.toFixed(2)}`],
      ["Average Latency", `${stats.averageLatency}ms`],
    ]
      .map((row) => row.join(","))
      .join("\n");

    const blob = new Blob([csvContent], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `analytics-${timeRange}-${Date.now()}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-center">
          <BarChart3 className="w-12 h-12 mx-auto mb-4 text-purple-600 animate-pulse" />
          <p className="text-zinc-600 dark:text-zinc-400">Loading analytics...</p>
        </div>
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="text-center">
          <p className="text-zinc-600 dark:text-zinc-400">Failed to load analytics</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-900 p-6">
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-zinc-900 dark:text-white">Analytics</h1>
            <p className="text-zinc-600 dark:text-zinc-400 mt-1">
              Track your usage and performance metrics
            </p>
          </div>

          <div className="flex items-center gap-3">
            {/* Time Range Selector */}
            <div className="flex items-center gap-2 bg-white dark:bg-zinc-800 rounded-lg p-1 border border-zinc-200 dark:border-zinc-700">
              {(["7d", "30d", "90d"] as const).map((range) => (
                <button
                  key={range}
                  onClick={() => setTimeRange(range)}
                  className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                    timeRange === range
                      ? "bg-purple-600 text-white"
                      : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-700"
                  }`}
                >
                  {range === "7d" ? "7 Days" : range === "30d" ? "30 Days" : "90 Days"}
                </button>
              ))}
            </div>

            <Button onClick={exportData} variant="outline">
              <Download className="w-4 h-4 mr-2" />
              Export
            </Button>
          </div>
        </div>

        {/* Stats Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard
            icon={<MessageSquare className="w-5 h-5" />}
            label="Conversations"
            value={stats.totalConversations.toLocaleString()}
            trend="+12%"
          />
          <StatCard
            icon={<Mic className="w-5 h-5" />}
            label="Messages"
            value={stats.totalMessages.toLocaleString()}
            trend="+8%"
          />
          <StatCard
            icon={<Volume2 className="w-5 h-5" />}
            label="Audio Minutes"
            value={stats.totalAudioMinutes.toLocaleString()}
            trend="+15%"
          />
          <StatCard
            icon={<DollarSign className="w-5 h-5" />}
            label="Total Cost"
            value={`$${stats.totalCost.toFixed(2)}`}
            trend="+5%"
          />
          <StatCard
            icon={<Clock className="w-5 h-5" />}
            label="Avg Latency"
            value={`${stats.averageLatency}ms`}
            trend="-3%"
            trendPositive={false}
          />
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Conversations by Day */}
          <div className="bg-white dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700 p-6">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-white mb-4">
              Conversations Over Time
            </h2>
            <div className="space-y-3">
              {stats.conversationsByDay.map((day) => (
                <div key={day.date} className="flex items-center gap-3">
                  <div className="text-sm text-zinc-600 dark:text-zinc-400 w-24">
                    {new Date(day.date).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                    })}
                  </div>
                  <div className="flex-1 bg-zinc-100 dark:bg-zinc-700 rounded-full h-8 overflow-hidden">
                    <div
                      className="bg-purple-600 h-full flex items-center justify-end pr-3 text-white text-sm font-medium"
                      style={{
                        width: `${(day.count / Math.max(...stats.conversationsByDay.map((d) => d.count))) * 100}%`,
                      }}
                    >
                      {day.count}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Messages by Model */}
          <div className="bg-white dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700 p-6">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-white mb-4">
              Messages by Model
            </h2>
            <div className="space-y-4">
              {stats.messagesByModel.map((model, idx) => {
                const colors = ["bg-purple-600", "bg-blue-600", "bg-green-600"];
                const percentage = (
                  (model.count / stats.totalMessages) *
                  100
                ).toFixed(1);
                return (
                  <div key={model.model}>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-medium text-zinc-900 dark:text-white">
                        {model.model}
                      </span>
                      <span className="text-sm text-zinc-600 dark:text-zinc-400">
                        {model.count} ({percentage}%)
                      </span>
                    </div>
                    <div className="w-full bg-zinc-100 dark:bg-zinc-700 rounded-full h-2">
                      <div
                        className={`${colors[idx % colors.length]} h-full rounded-full`}
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Cost by Service */}
          <div className="bg-white dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700 p-6">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-white mb-4">
              Cost Breakdown
            </h2>
            <div className="space-y-4">
              {stats.costByService.map((service, idx) => {
                const colors = ["bg-red-600", "bg-orange-600", "bg-yellow-600"];
                const percentage = ((service.cost / stats.totalCost) * 100).toFixed(1);
                return (
                  <div key={service.service}>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-medium text-zinc-900 dark:text-white">
                        {service.service}
                      </span>
                      <span className="text-sm text-zinc-600 dark:text-zinc-400">
                        ${service.cost.toFixed(2)} ({percentage}%)
                      </span>
                    </div>
                    <div className="w-full bg-zinc-100 dark:bg-zinc-700 rounded-full h-2">
                      <div
                        className={`${colors[idx % colors.length]} h-full rounded-full`}
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Performance Metrics */}
          <div className="bg-white dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700 p-6">
            <h2 className="text-lg font-semibold text-zinc-900 dark:text-white mb-4">
              Performance Metrics
            </h2>
            <div className="space-y-4">
              <MetricRow label="Average Response Time" value={`${stats.averageLatency}ms`} />
              <MetricRow
                label="Messages per Conversation"
                value={(stats.totalMessages / stats.totalConversations).toFixed(1)}
              />
              <MetricRow
                label="Audio per Message"
                value={`${(stats.totalAudioMinutes / stats.totalMessages).toFixed(1)} min`}
              />
              <MetricRow
                label="Cost per Message"
                value={`$${(stats.totalCost / stats.totalMessages).toFixed(3)}`}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

interface StatCardProps {
  icon: React.ReactNode;
  label: string;
  value: string;
  trend?: string;
  trendPositive?: boolean;
}

function StatCard({ icon, label, value, trend, trendPositive = true }: StatCardProps) {
  return (
    <div className="bg-white dark:bg-zinc-800 rounded-lg border border-zinc-200 dark:border-zinc-700 p-6">
      <div className="flex items-center justify-between mb-2">
        <div className="text-zinc-600 dark:text-zinc-400">{icon}</div>
        {trend && (
          <div
            className={`flex items-center gap-1 text-sm font-medium ${
              trendPositive ? "text-green-600" : "text-red-600"
            }`}
          >
            <TrendingUp className="w-4 h-4" />
            {trend}
          </div>
        )}
      </div>
      <div className="text-2xl font-bold text-zinc-900 dark:text-white">{value}</div>
      <div className="text-sm text-zinc-600 dark:text-zinc-400 mt-1">{label}</div>
    </div>
  );
}

interface MetricRowProps {
  label: string;
  value: string;
}

function MetricRow({ label, value }: MetricRowProps) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-zinc-600 dark:text-zinc-400">{label}</span>
      <span className="text-sm font-medium text-zinc-900 dark:text-white">{value}</span>
    </div>
  );
}