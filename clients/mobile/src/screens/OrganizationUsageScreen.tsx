import { useMemo, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { orgId as configuredOrgId } from "../config";
import { useToast } from "../components/ToastProvider";
import type { RootStackParamList } from "../navigation/types";
import { getOrganizationUsage } from "../services/voiceforge";

type Props = NativeStackScreenProps<RootStackParamList, "OrganizationUsage">;
type UsagePeriod = "day" | "week" | "month" | "custom";

const PERIOD_OPTIONS: Array<{ label: string; value: UsagePeriod }> = [
  { label: "Day", value: "day" },
  { label: "Week", value: "week" },
  { label: "Month", value: "month" },
  { label: "Custom", value: "custom" },
];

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

export function OrganizationUsageScreen({}: Props) {
  const { showToast } = useToast();
  const now = useMemo(() => new Date(), []);
  const [orgId, setOrgId] = useState(configuredOrgId ?? "");
  const [period, setPeriod] = useState<UsagePeriod>("day");
  const [start, setStart] = useState(
    toDateInputValue(new Date(now.getTime() - 6 * 24 * 60 * 60 * 1000)),
  );
  const [end, setEnd] = useState(toDateInputValue(now));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [usage, setUsage] = useState<Awaited<ReturnType<typeof getOrganizationUsage>> | null>(null);

  const members = useMemo(() => {
    if (!usage) {
      return [];
    }
    return Object.entries(usage.members).sort((left, right) => right[1].tokens_period - left[1].tokens_period);
  }, [usage]);

  const loadUsage = async () => {
    const normalizedOrgId = orgId.trim();
    if (!normalizedOrgId) {
      const message = "Organization ID is required";
      setError(message);
      showToast({ message, tone: "error" });
      return;
    }

    setLoading(true);
    setError("");
    try {
      const payload =
        period === "custom"
          ? await getOrganizationUsage(normalizedOrgId, { start: start.trim(), end: end.trim() })
          : await getOrganizationUsage(normalizedOrgId, { period });
      setUsage(payload);
      showToast({ message: "Organization usage updated", tone: "success" });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load organization usage";
      setError(message);
      setUsage(null);
      showToast({ message, tone: "error" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <Text style={styles.header}>Organization Usage</Text>
      <Text style={styles.subtitle}>Admin usage, token, and cost insights by member.</Text>

      <View style={styles.card}>
        <Text style={styles.label}>Organization ID</Text>
        <TextInput
          style={styles.input}
          value={orgId}
          onChangeText={setOrgId}
          placeholder="org_123"
          placeholderTextColor="#6f86ab"
          autoCapitalize="none"
        />

        <Text style={styles.label}>Period</Text>
        <View style={styles.periodRow}>
          {PERIOD_OPTIONS.map((option) => (
            <Pressable
              key={option.value}
              style={({ pressed }) => [
                styles.periodButton,
                period === option.value && styles.periodButtonActive,
                pressed && styles.buttonPressed,
              ]}
              onPress={() => setPeriod(option.value)}
            >
              <Text style={[styles.periodButtonText, period === option.value && styles.periodButtonTextActive]}>
                {option.label}
              </Text>
            </Pressable>
          ))}
        </View>

        {period === "custom" ? (
          <View style={styles.rangeRow}>
            <View style={styles.rangeField}>
              <Text style={styles.label}>Start (YYYY-MM-DD)</Text>
              <TextInput
                style={styles.input}
                value={start}
                onChangeText={setStart}
                placeholder="2026-02-01"
                placeholderTextColor="#6f86ab"
                autoCapitalize="none"
              />
            </View>
            <View style={styles.rangeField}>
              <Text style={styles.label}>End (YYYY-MM-DD)</Text>
              <TextInput
                style={styles.input}
                value={end}
                onChangeText={setEnd}
                placeholder="2026-02-07"
                placeholderTextColor="#6f86ab"
                autoCapitalize="none"
              />
            </View>
          </View>
        ) : null}

        <Pressable
          style={({ pressed }) => [
            styles.primaryButton,
            pressed && styles.buttonPressed,
            loading && styles.buttonDisabled,
          ]}
          disabled={loading}
          onPress={() => {
            void loadUsage();
          }}
        >
          {loading ? (
            <ActivityIndicator size="small" color="#ffffff" />
          ) : (
            <Text style={styles.primaryButtonText}>Load Usage</Text>
          )}
        </Pressable>
        {error ? <Text style={styles.error}>{error}</Text> : null}
      </View>

      {usage ? (
        <>
          <View style={styles.metricsGrid}>
            <MetricCard label="Calls" value={usage.totals.calls_period.toLocaleString()} />
            <MetricCard label="Tokens" value={usage.totals.tokens_period.toLocaleString()} />
            <MetricCard label="Cost" value={formatCurrency(usage.totals.cost_usd_period)} />
            <MetricCard label="Conversations" value={usage.totals.conversations_period.toLocaleString()} />
          </View>

          <View style={styles.card}>
            <Text style={styles.cardTitle}>
              Members ({usage.period.name}, {usage.period.window_days} day(s))
            </Text>
            <Text style={styles.meta}>Generated: {formatTimestamp(usage.generated_at)}</Text>
            {members.length > 0 ? (
              members.map(([memberId, member]) => (
                <View key={memberId} style={styles.memberRow}>
                  <Text style={styles.memberId}>{memberId}</Text>
                  <Text style={styles.memberMeta}>
                    Role {member.role} | Calls {member.calls_period} | Tokens {member.tokens_period} | Cost{" "}
                    {formatCurrency(member.cost_usd_period)}
                  </Text>
                  <Text style={styles.memberMeta}>Last activity: {formatTimestamp(member.last_activity_at)}</Text>
                </View>
              ))
            ) : (
              <Text style={styles.meta}>No member usage in this window.</Text>
            )}
          </View>
        </>
      ) : null}
    </ScrollView>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.metricCard}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text style={styles.metricValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: "#0b1220",
  },
  content: {
    padding: 12,
    gap: 12,
  },
  header: {
    color: "#eff6ff",
    fontWeight: "700",
    fontSize: 20,
  },
  subtitle: {
    color: "#90a9cf",
    fontSize: 12,
  },
  card: {
    borderWidth: 1,
    borderColor: "#24324b",
    borderRadius: 12,
    backgroundColor: "#101b2f",
    padding: 10,
    gap: 8,
  },
  cardTitle: {
    color: "#d9e8ff",
    fontSize: 14,
    fontWeight: "700",
  },
  label: {
    color: "#8aa3cc",
    fontSize: 11,
    fontWeight: "600",
  },
  input: {
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    color: "#e8f0ff",
    backgroundColor: "#13213a",
    paddingHorizontal: 10,
    paddingVertical: 8,
    fontSize: 12,
  },
  periodRow: {
    flexDirection: "row",
    gap: 6,
  },
  periodButton: {
    flex: 1,
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    backgroundColor: "#13213a",
    paddingVertical: 8,
    alignItems: "center",
  },
  periodButtonActive: {
    borderColor: "#2f6df6",
    backgroundColor: "#1a2c4f",
  },
  periodButtonText: {
    color: "#c7d6f1",
    fontSize: 11,
    fontWeight: "700",
  },
  periodButtonTextActive: {
    color: "#eff5ff",
  },
  rangeRow: {
    flexDirection: "row",
    gap: 8,
  },
  rangeField: {
    flex: 1,
    gap: 4,
  },
  primaryButton: {
    borderRadius: 8,
    backgroundColor: "#2f6df6",
    paddingVertical: 10,
    alignItems: "center",
  },
  primaryButtonText: {
    color: "#ffffff",
    fontSize: 12,
    fontWeight: "700",
  },
  buttonPressed: {
    opacity: 0.82,
  },
  buttonDisabled: {
    opacity: 0.45,
  },
  error: {
    color: "#ff9ba7",
    fontSize: 11,
  },
  metricsGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  metricCard: {
    width: "48%",
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 10,
    backgroundColor: "#13213a",
    padding: 10,
  },
  metricLabel: {
    color: "#8aa3cc",
    fontSize: 10,
    fontWeight: "700",
  },
  metricValue: {
    marginTop: 4,
    color: "#e8f0ff",
    fontSize: 16,
    fontWeight: "700",
  },
  meta: {
    color: "#8aa3cc",
    fontSize: 11,
  },
  memberRow: {
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    backgroundColor: "#13213a",
    padding: 9,
    gap: 3,
  },
  memberId: {
    color: "#e8f0ff",
    fontSize: 12,
    fontWeight: "700",
  },
  memberMeta: {
    color: "#8aa3cc",
    fontSize: 11,
  },
});
