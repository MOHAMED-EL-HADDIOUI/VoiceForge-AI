import {
  Activity,
  CalendarRange,
  Coins,
  DollarSign,
  PhoneCall,
  RefreshCw,
  Users,
} from "lucide-react";
import { useCallback, useMemo, useState, type ComponentType } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { env } from "@/lib/env";
import { organizationsAPI } from "@/services/api/organizations";
import type { OrganizationUsageResponse } from "@voiceforge/sdk";

type PresetPeriod = "day" | "week" | "month" | "custom";

function toDateInputValue(value: Date): string {
  return value.toISOString().slice(0, 10);
}

function formatCurrency(value: number): string {
  return `$${value.toFixed(6)}`;
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "N/A";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "N/A";
  }
  return parsed.toLocaleString();
}

export default function OrganizationUsagePage(): JSX.Element {
  const now = useMemo(() => new Date(), []);
  const [orgId, setOrgId] = useState(env.orgId ?? "");
  const [period, setPeriod] = useState<PresetPeriod>("day");
  const [start, setStart] = useState(
    toDateInputValue(new Date(now.getTime() - 6 * 24 * 60 * 60 * 1000)),
  );
  const [end, setEnd] = useState(toDateInputValue(now));
  const [loading, setLoading] = useState(false);
  const [usage, setUsage] = useState<OrganizationUsageResponse | null>(null);
  const [error, setError] = useState("");

  const fetchUsage = useCallback(async () => {
    const normalizedOrgId = orgId.trim();
    if (!normalizedOrgId) {
      setError("Organization ID is required");
      setUsage(null);
      return;
    }

    setLoading(true);
    setError("");
    try {
      const response =
        period === "custom"
          ? await organizationsAPI.getUsage({
              orgId: normalizedOrgId,
              start,
              end,
            })
          : await organizationsAPI.getUsage({
              orgId: normalizedOrgId,
              period,
            });
      setUsage(response);
    } catch (err) {
      setUsage(null);
      setError(err instanceof Error ? err.message : "Failed to load organization usage");
    } finally {
      setLoading(false);
    }
  }, [end, orgId, period, start]);

  const members = useMemo(() => {
    if (!usage) {
      return [];
    }
    return Object.entries(usage.members).sort((left, right) => right[1].tokens_period - left[1].tokens_period);
  }, [usage]);

  return (
    <section className="flex h-full w-full flex-col overflow-auto bg-zinc-50 dark:bg-zinc-950">
      <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-10 dark:border-zinc-800/50 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-10 top-0 h-48 w-48 rounded-full bg-brand/10 blur-3xl" />
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-3">
          <div className="inline-flex w-fit items-center gap-2 rounded-full bg-zinc-100 px-3 py-1 dark:bg-zinc-800">
            <Activity className="h-3 w-3 text-brand" />
            <span className="text-[10px] font-black uppercase tracking-wider text-zinc-500">
              Organization Admin
            </span>
          </div>
          <h1 className="text-3xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Organization Usage
          </h1>
          <p className="max-w-2xl text-sm text-zinc-500">
            Monitor calls, tokens, and cost by member. Use presets or a custom date range for audits.
          </p>
        </div>
      </div>

      <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-8">
        <div className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-5">
            <div className="lg:col-span-2">
              <label htmlFor="org-id" className="mb-1 block text-xs font-bold uppercase tracking-wider text-zinc-500">
                Organization ID
              </label>
              <Input
                id="org-id"
                value={orgId}
                onChange={(event) => setOrgId(event.target.value)}
                placeholder="org_123"
              />
            </div>
            <div>
              <label htmlFor="period" className="mb-1 block text-xs font-bold uppercase tracking-wider text-zinc-500">
                Period
              </label>
              <select
                id="period"
                className="h-10 w-full rounded-md border border-zinc-200 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={period}
                onChange={(event) => setPeriod(event.target.value as PresetPeriod)}
              >
                <option value="day">Day</option>
                <option value="week">Week</option>
                <option value="month">Month</option>
                <option value="custom">Custom</option>
              </select>
            </div>
            <div>
              <label htmlFor="start" className="mb-1 block text-xs font-bold uppercase tracking-wider text-zinc-500">
                Start
              </label>
              <Input
                id="start"
                type="date"
                value={start}
                onChange={(event) => setStart(event.target.value)}
                disabled={period !== "custom"}
              />
            </div>
            <div>
              <label htmlFor="end" className="mb-1 block text-xs font-bold uppercase tracking-wider text-zinc-500">
                End
              </label>
              <Input
                id="end"
                type="date"
                value={end}
                onChange={(event) => setEnd(event.target.value)}
                disabled={period !== "custom"}
              />
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <p className="text-xs text-zinc-500">
              {usage
                ? `Last generated ${formatTimestamp(usage.generated_at)}`
                : "No usage snapshot loaded"}
            </p>
            <Button className="gap-2" disabled={loading} onClick={() => void fetchUsage()}>
              <RefreshCw className={["h-4 w-4", loading ? "animate-spin" : ""].join(" ")} />
              {loading ? "Loading..." : "Load Usage"}
            </Button>
          </div>
          {error ? <p className="mt-3 text-sm text-rose-500">{error}</p> : null}
        </div>

        {usage ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <MetricCard
                label="Calls (Period)"
                value={usage.totals.calls_period.toLocaleString()}
                icon={PhoneCall}
              />
              <MetricCard
                label="Tokens (Period)"
                value={usage.totals.tokens_period.toLocaleString()}
                icon={Coins}
              />
              <MetricCard
                label="Cost (Period)"
                value={formatCurrency(usage.totals.cost_usd_period)}
                icon={DollarSign}
              />
              <MetricCard
                label="Conversations"
                value={usage.totals.conversations_period.toLocaleString()}
                icon={CalendarRange}
              />
            </div>

            <div className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Users className="h-4 w-4 text-brand" />
                  <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Member Breakdown</h2>
                </div>
                <p className="text-xs text-zinc-500">
                  {usage.period.name} window ({usage.period.window_days} day(s))
                </p>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[920px] border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-zinc-200 text-xs uppercase tracking-wider text-zinc-500 dark:border-zinc-800">
                      <th className="py-2 pr-4">Member</th>
                      <th className="py-2 pr-4">Role</th>
                      <th className="py-2 pr-4">Calls</th>
                      <th className="py-2 pr-4">Tokens In</th>
                      <th className="py-2 pr-4">Tokens Out</th>
                      <th className="py-2 pr-4">Tokens Total</th>
                      <th className="py-2 pr-4">Cost</th>
                      <th className="py-2 pr-4">Conversations</th>
                      <th className="py-2">Last Activity</th>
                    </tr>
                  </thead>
                  <tbody>
                    {members.length > 0 ? (
                      members.map(([memberId, member]) => (
                        <tr
                          key={memberId}
                          className="border-b border-zinc-100 last:border-b-0 dark:border-zinc-800/60"
                        >
                          <td className="py-3 pr-4 font-medium text-zinc-900 dark:text-zinc-100">{memberId}</td>
                          <td className="py-3 pr-4 text-zinc-600 dark:text-zinc-300">{member.role}</td>
                          <td className="py-3 pr-4">{member.calls_period.toLocaleString()}</td>
                          <td className="py-3 pr-4">{member.tokens_in_period.toLocaleString()}</td>
                          <td className="py-3 pr-4">{member.tokens_out_period.toLocaleString()}</td>
                          <td className="py-3 pr-4">{member.tokens_period.toLocaleString()}</td>
                          <td className="py-3 pr-4">{formatCurrency(member.cost_usd_period)}</td>
                          <td className="py-3 pr-4">{member.conversations_period.toLocaleString()}</td>
                          <td className="py-3">{formatTimestamp(member.last_activity_at)}</td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td className="py-6 text-center text-zinc-500" colSpan={9}>
                          No organization member usage found for this window.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </section>
  );
}

function MetricCard({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: string;
  icon: ComponentType<{ className?: string }>;
}): JSX.Element {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-brand/10 text-brand">
        <Icon className="h-5 w-5" />
      </div>
      <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400">{label}</p>
      <p className="mt-1 text-2xl font-black tracking-tighter text-zinc-900 dark:text-zinc-100">{value}</p>
    </div>
  );
}
