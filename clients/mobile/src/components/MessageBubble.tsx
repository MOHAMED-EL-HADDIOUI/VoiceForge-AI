import { StyleSheet, Text, View } from "react-native";

import type { ChatMessage } from "../types";


interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const toneStyle =
    message.role === "assistant"
      ? styles.assistant
      : message.role === "user"
        ? styles.user
        : styles.system;

  return (
    <View style={[styles.wrapper, toneStyle]}>
      <Text style={styles.role}>{message.role}</Text>
      <Text style={styles.body}>{message.text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 10,
    marginBottom: 10,
  },
  role: {
    color: "#8db0ff",
    fontWeight: "700",
    marginBottom: 4,
    textTransform: "uppercase",
    fontSize: 11,
    letterSpacing: 0.4,
  },
  body: {
    color: "#e6eeff",
    fontSize: 14,
    lineHeight: 20,
  },
  assistant: {
    borderColor: "#1f3d5d",
    backgroundColor: "#0f2238",
  },
  user: {
    borderColor: "#274353",
    backgroundColor: "#123027",
  },
  system: {
    borderColor: "#2f3b52",
    backgroundColor: "#101a2b",
  },
});
