import { useCallback, useState } from "react";
import {
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useFocusEffect } from "@react-navigation/native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { useToast } from "../components/ToastProvider";
import { ConversationListSkeleton } from "../components/Skeleton";
import { loadConversationPreviews, saveConversationPreviews } from "../storage";
import { getVoiceForgeClient } from "../services/voiceforge";
import type { ConversationPreview } from "../types";
import type { RootStackParamList } from "../navigation/types";


type Props = NativeStackScreenProps<RootStackParamList, "Conversations">;

export function ConversationsScreen({ navigation }: Props) {
  const { showToast } = useToast();
  const [items, setItems] = useState<ConversationPreview[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await getVoiceForgeClient().listConversations(40);
      const mapped: ConversationPreview[] = response.conversations.map((item) => ({
        conversationId: item.conversation_id,
        title: item.title,
        updatedAt: item.updated_at,
      }));
      setItems(mapped);
      await saveConversationPreviews(mapped);
    } catch (err) {
      const cached = await loadConversationPreviews();
      setItems(cached);
      const message = err instanceof Error ? err.message : "Failed to load conversations";
      setError(message);
      showToast({ message, tone: "error" });
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useFocusEffect(
    useCallback(() => {
      void refresh();
    }, [refresh]),
  );

  return (
    <View style={styles.screen}>
      <View style={styles.header}>
        <Text style={styles.title}>Conversations</Text>
        <View style={styles.headerActions}>
          <Pressable
            style={({ pressed }) => [styles.usageButton, pressed && styles.buttonPressed]}
            onPress={() => navigation.navigate("OrganizationUsage")}
          >
            <Text style={styles.usageButtonText}>Org</Text>
          </Pressable>
          <Pressable
            style={({ pressed }) => [styles.toolsButton, pressed && styles.buttonPressed]}
            onPress={() => navigation.navigate("VoiceTools")}
          >
            <Text style={styles.toolsButtonText}>Tools</Text>
          </Pressable>
          <Pressable
            style={({ pressed }) => [styles.newButton, pressed && styles.buttonPressed]}
            onPress={() => navigation.navigate("ConversationDetail", {})}
          >
            <Text style={styles.newButtonText}>New</Text>
          </Pressable>
        </View>
      </View>
      {loading ? <ConversationListSkeleton /> : null}
      {error ? (
        <View style={styles.errorContainer}>
          <Text style={styles.error}>{error}</Text>
          <Pressable style={styles.retryButton} onPress={() => void refresh()}>
            <Text style={styles.retryText}>Retry</Text>
          </Pressable>
        </View>
      ) : null}
      <FlatList
        data={items}
        keyExtractor={(item) => item.conversationId}
        renderItem={({ item }) => (
          <Pressable
            style={styles.item}
            onPress={() =>
              navigation.navigate("ConversationDetail", {
                conversationId: item.conversationId,
                title: item.title,
              })
            }
          >
            <Text style={styles.itemTitle} numberOfLines={1}>
              {item.title}
            </Text>
            <Text style={styles.itemMeta}>
              {new Date(item.updatedAt).toLocaleString()}
            </Text>
          </Pressable>
        )}
        ListEmptyComponent={<Text style={styles.empty}>No conversations yet.</Text>}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    paddingHorizontal: 14,
    paddingTop: 14,
    backgroundColor: "#0b1220",
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 12,
  },
  title: {
    color: "#eff5ff",
    fontWeight: "700",
    fontSize: 22,
  },
  headerActions: {
    flexDirection: "row",
    gap: 8,
  },
  usageButton: {
    backgroundColor: "#13213a",
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#2f3f5f",
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  usageButtonText: {
    color: "#d6e3ff",
    fontWeight: "700",
  },
  toolsButton: {
    backgroundColor: "#152644",
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#2f446d",
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  toolsButtonText: {
    color: "#d6e3ff",
    fontWeight: "700",
  },
  newButton: {
    backgroundColor: "#2f6df6",
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  newButtonText: {
    color: "#ffffff",
    fontWeight: "700",
  },
  buttonPressed: {
    opacity: 0.82,
  },
  item: {
    borderWidth: 1,
    borderColor: "#263756",
    borderRadius: 12,
    backgroundColor: "#101b2f",
    padding: 12,
    marginBottom: 10,
  },
  itemTitle: {
    color: "#dfe9ff",
    fontWeight: "700",
    fontSize: 15,
  },
  itemMeta: {
    marginTop: 4,
    color: "#91a5ca",
    fontSize: 12,
  },
  error: {
    color: "#ff9ba7",
    marginBottom: 8,
  },
  errorContainer: {
    marginBottom: 12,
  },
  retryButton: {
    backgroundColor: "#2f6df6",
    borderRadius: 8,
    paddingHorizontal: 16,
    paddingVertical: 8,
    alignSelf: "flex-start",
  },
  retryText: {
    color: "#ffffff",
    fontWeight: "600",
  },
  empty: {
    color: "#8aa0c4",
    marginTop: 20,
    textAlign: "center",
  },
});
