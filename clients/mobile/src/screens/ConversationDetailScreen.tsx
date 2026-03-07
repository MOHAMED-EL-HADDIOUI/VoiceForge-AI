import { useCallback, useEffect, useRef, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { Audio } from "expo-av";
import { useNetInfo } from "@react-native-community/netinfo";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";
import type { StreamConversationOptions, StreamEvent } from "@voiceforge/sdk";

import { Composer } from "../components/Composer";
import { ConnectionBanner } from "../components/ConnectionBanner";
import { useToast } from "../components/ToastProvider";
import { MessageBubble } from "../components/MessageBubble";
import { notifyAssistantMessage } from "../services/notifications";
import { flushOfflineQueue } from "../services/offlineQueue";
import { getVoiceForgeClient, startConversationStream } from "../services/voiceforge";
import {
  enqueueOfflineMessage,
  loadConversationMessages,
  saveConversationMessages,
  upsertConversationPreview,
} from "../storage";
import type { RootStackParamList } from "../navigation/types";
import type { ChatMessage } from "../types";

const MAX_STREAM_RETRIES = 2;

type Props = NativeStackScreenProps<RootStackParamList, "ConversationDetail">;

interface ActiveStreamSession {
  conversationId: string;
  message: string;
  requestId: string;
  retryCount: number;
  finalized: boolean;
}

function messageId(): string {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function createMessage(role: ChatMessage["role"], text: string): ChatMessage {
  return {
    id: messageId(),
    role,
    text,
    timestamp: new Date().toISOString(),
  };
}

export function ConversationDetailScreen({ route }: Props) {
  const { showToast } = useToast();
  const [conversationId, setConversationId] = useState(route.params?.conversationId ?? "");
  const [messages, setMessages] = useState<ChatMessage[]>([
    createMessage("system", "VoiceForge mobile conversation ready."),
  ]);
  const [input, setInput] = useState("");
  const [status, setStatus] = useState("Idle");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamDraft, setStreamDraft] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isSending, setIsSending] = useState(false);

  const netInfo = useNetInfo();
  const scrollRef = useRef<ScrollView | null>(null);
  const streamStopRef = useRef<(() => void) | null>(null);
  const streamDraftRef = useRef("");
  const activeStreamRef = useRef<ActiveStreamSession | null>(null);
  const recordingRef = useRef<Audio.Recording | null>(null);

  const notifyStatus = useCallback(
    (message: string, tone: "info" | "success" | "error") => {
      setStatus(message);
      showToast({ message, tone });
    },
    [showToast],
  );

  const appendMessages = useCallback((next: ChatMessage[]) => {
    setMessages((prev) => [...prev, ...next]);
  }, []);

  useEffect(() => {
    void (async () => {
      const initialId = route.params?.conversationId ?? "";
      if (!initialId) {
        return;
      }
      setConversationId(initialId);
      const cached = await loadConversationMessages(initialId);
      if (cached.length > 0) {
        setMessages(cached);
      }
      try {
        const session = await getVoiceForgeClient().getConversation(initialId);
        const serverMessages: ChatMessage[] = Array.isArray(session.turns)
          ? session.turns.map((turn) =>
              createMessage(
                turn.role === "assistant" || turn.role === "user" || turn.role === "system"
                  ? turn.role
                  : "system",
                turn.text,
              ),
            )
          : [];
        if (serverMessages.length > 0) {
          setMessages(serverMessages);
        }
      } catch {
        // cached fallback is already applied
      }
    })();
  }, [route.params?.conversationId]);

  useEffect(() => {
    if (!conversationId) {
      return;
    }
    void saveConversationMessages(conversationId, messages);
    void upsertConversationPreview({
      conversationId,
      title: messages.find((item) => item.role === "user")?.text.slice(0, 60) || "Untitled conversation",
      updatedAt: new Date().toISOString(),
    });
  }, [conversationId, messages]);

  useEffect(() => {
    scrollRef.current?.scrollToEnd({ animated: true });
  }, [messages, streamDraft]);

  useEffect(() => {
    if (!netInfo.isConnected) {
      return;
    }
    void (async () => {
      const result = await flushOfflineQueue();
      if (result.delivered > 0) {
        notifyStatus(`Delivered ${result.delivered} queued message(s)`, "success");
      }
    })();
  }, [netInfo.isConnected, notifyStatus]);

  const handleSendRest = useCallback(async () => {
    const message = input.trim();
    if (!message || isStreaming || isSending) {
      return;
    }
    setIsSending(true);
    setStatus("Sending REST...");
    try {
      const response = await getVoiceForgeClient().sendConversationTurn({
        conversation_id: conversationId || undefined,
        message,
      });
      setConversationId(response.conversation_id);
      appendMessages([
        createMessage("user", message),
        createMessage("assistant", response.response_text),
      ]);
      setInput("");
      setStatus(`REST ${response.latency_ms}ms`);
      await notifyAssistantMessage(response.response_text);
    } catch (error) {
      await enqueueOfflineMessage({ conversationId: conversationId || null, message });
      notifyStatus("Offline queue: message stored", "info");
      if (error instanceof Error && error.message) {
        // keep latest error detail available in status history.
      }
    } finally {
      setIsSending(false);
    }
  }, [appendMessages, conversationId, input, isSending, isStreaming]);

  const openStream = useCallback(
    (session: ActiveStreamSession) => {
      activeStreamRef.current = session;
      setIsStreaming(true);
      setStatus(`Streaming attempt ${session.retryCount + 1}/${MAX_STREAM_RETRIES + 1}`);

      const options: StreamConversationOptions = {
        conversationId: session.conversationId,
        message: session.message,
        requestId: session.requestId,
        onEvent: async (event: StreamEvent) => {
          if (event.event === "start") {
            setConversationId(event.conversation_id);
            return;
          }
          if (event.event === "chunk") {
            setStreamDraft((prev) => {
              const next = prev + event.token;
              streamDraftRef.current = next;
              return next;
            });
            return;
          }
          if (event.event === "end") {
            session.finalized = true;
            setIsStreaming(false);
            const completed = streamDraftRef.current.trim();
            streamDraftRef.current = "";
            setStreamDraft("");
            if (completed) {
              appendMessages([createMessage("assistant", completed)]);
              await notifyAssistantMessage(completed);
            }
            notifyStatus("Stream complete", "success");
            activeStreamRef.current = null;
            return;
          }
          if (event.event === "error") {
            session.finalized = true;
            setIsStreaming(false);
            notifyStatus(event.detail, "error");
            streamDraftRef.current = "";
            setStreamDraft("");
            activeStreamRef.current = null;
          }
        },
        onError: (error) => {
          notifyStatus(error.message, "error");
        },
        onClose: () => {
          streamStopRef.current = null;
          if (session.finalized) {
            return;
          }
          if (session.retryCount >= MAX_STREAM_RETRIES) {
            notifyStatus("Stream closed", "error");
            setIsStreaming(false);
            activeStreamRef.current = null;
            return;
          }
          session.retryCount += 1;
          const delayMs = session.retryCount * 600;
          setStatus(`Reconnecting stream in ${delayMs}ms...`);
          setTimeout(() => {
            if (activeStreamRef.current === session && !session.finalized) {
              openStream(session);
            }
          }, delayMs);
        },
      };

      try {
        streamStopRef.current = startConversationStream(options);
      } catch (error) {
        setIsStreaming(false);
        notifyStatus(error instanceof Error ? error.message : "Failed to start stream", "error");
      }
    },
    [appendMessages, notifyStatus],
  );

  const handleSendStream = useCallback(async () => {
    const message = input.trim();
    if (!message || isStreaming || isSending) {
      return;
    }

    if (!netInfo.isConnected) {
      await enqueueOfflineMessage({ conversationId: conversationId || null, message });
      notifyStatus("Offline queue: message stored", "info");
      setInput("");
      return;
    }

    const session: ActiveStreamSession = {
      conversationId: conversationId || `mobile-${Date.now()}`,
      message,
      requestId: `stream-${Date.now()}`,
      retryCount: 0,
      finalized: false,
    };
    appendMessages([createMessage("user", message)]);
    setInput("");
    setStreamDraft("");
    streamDraftRef.current = "";
    openStream(session);
  }, [appendMessages, conversationId, input, isSending, isStreaming, netInfo.isConnected, openStream]);

  const handleStopStream = useCallback(() => {
    const active = activeStreamRef.current;
    if (active) {
      active.finalized = true;
    }
    streamStopRef.current?.();
    streamStopRef.current = null;
    activeStreamRef.current = null;
    setIsStreaming(false);
    notifyStatus("Stream stopped", "info");
  }, [notifyStatus]);

  const handleToggleRecording = useCallback(async () => {
    if (isRecording) {
      const recording = recordingRef.current;
      if (!recording) {
        setIsRecording(false);
        return;
      }
      try {
        await recording.stopAndUnloadAsync();
        const uri = recording.getURI();
        recordingRef.current = null;
        await Audio.setAudioModeAsync({
          allowsRecordingIOS: false,
          playsInSilentModeIOS: true,
        });
        setIsRecording(false);
        setStatus("Recording saved");
        if (uri) {
          setInput((prev) => (prev ? prev : `Audio clip: ${uri}`));
        }
      } catch {
        setIsRecording(false);
        notifyStatus("Failed to stop recording", "error");
      }
      return;
    }

    try {
      const permission = await Audio.requestPermissionsAsync();
      if (!permission.granted) {
        notifyStatus("Microphone permission denied", "error");
        return;
      }
      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true,
      });
      const recording = new Audio.Recording();
      await recording.prepareToRecordAsync(Audio.RecordingOptionsPresets.HIGH_QUALITY);
      await recording.startAsync();
      recordingRef.current = recording;
      setIsRecording(true);
      setStatus("Recording...");
    } catch {
      notifyStatus("Failed to start recording", "error");
    }
  }, [isRecording, notifyStatus]);

  useEffect(
    () => () => {
      streamStopRef.current?.();
      streamStopRef.current = null;
      activeStreamRef.current = null;
      const recording = recordingRef.current;
      if (recording) {
        void recording.stopAndUnloadAsync();
      }
    },
    [],
  );

  return (
    <View style={styles.screen}>
      <ConnectionBanner status={status} />
      <Text style={styles.meta}>
        {conversationId ? `Conversation: ${conversationId}` : "Conversation: not started"}
      </Text>
      <ScrollView
        ref={scrollRef}
        style={styles.messages}
        contentContainerStyle={styles.messagesContent}
      >
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}
        {streamDraft ? (
          <View style={styles.draft}>
            <Text style={styles.draftRole}>assistant (streaming)</Text>
            <Text style={styles.draftText}>{streamDraft}</Text>
          </View>
        ) : null}
      </ScrollView>
      <Composer
        value={input}
        disabled={isSending}
        isStreaming={isStreaming}
        isRecording={isRecording}
        onChange={setInput}
        onSendRest={() => {
          void handleSendRest();
        }}
        onSendStream={() => {
          void handleSendStream();
        }}
        onToggleRecording={() => {
          void handleToggleRecording();
        }}
        onStopStream={handleStopStream}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: "#0b1220",
    paddingHorizontal: 12,
    paddingTop: 12,
  },
  meta: {
    color: "#8fa3c7",
    fontSize: 12,
    marginBottom: 8,
  },
  messages: {
    flex: 1,
  },
  messagesContent: {
    paddingBottom: 8,
  },
  draft: {
    borderWidth: 1,
    borderColor: "#32606c",
    borderRadius: 12,
    backgroundColor: "#0f2a31",
    padding: 10,
    marginBottom: 10,
  },
  draftRole: {
    color: "#8be7d1",
    fontWeight: "700",
    marginBottom: 4,
    textTransform: "uppercase",
    fontSize: 11,
  },
  draftText: {
    color: "#ddf8f1",
    fontSize: 14,
    lineHeight: 20,
  },
});
