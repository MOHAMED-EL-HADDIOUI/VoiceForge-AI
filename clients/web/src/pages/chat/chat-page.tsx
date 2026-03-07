import { Download, FileJson, Languages, Loader2, Pencil, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate, useParams } from "react-router-dom";

import { ModelSelector } from "@/components/ModelSelector";
import { AudioPlaybackBar } from "@/components/chat/audio-playback-bar";
import { Composer } from "@/components/chat/composer";
import { MessageList } from "@/components/chat/message-list";
import { TranslationPanel } from "@/components/chat/translation-panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { getErrorDetail, getErrorStatus } from "@/lib/api-error";
import { downloadJsonFile, downloadTextFile } from "@/lib/download";
import { sanitizeText } from "@/lib/sanitize";
import { listConversations, getConversation, sendConversationTurn, updateConversationTitle } from "@/services/api/conversations";
import { AudioStreamPlayer } from "@/services/audio/audio-stream-player";
import { streamConversation } from "@/services/ws/stream";
import { useChatStore } from "@/store/chat-store";
import { usePreferencesStore } from "@/store/preferences-store";
import type { Message } from "@/types/chat";

function createMessage(role: Message["role"], content: string, audioBlobKey?: string, modelId?: string): Message {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    createdAt: new Date().toISOString(),
    streaming: false,
    audioBlobKey,
    modelId,
  };
}

export default function ChatPage(): JSX.Element {
  const navigate = useNavigate();
  const params = useParams<{ conversationId?: string }>();

  const conversations = useChatStore((state) => state.conversations);
  const activeConversationId = useChatStore((state) => state.activeConversationId);
  const orderedConversationIds = useChatStore((state) => state.orderedConversationIds);
  const createConversation = useChatStore((state) => state.createConversation);
  const setActiveConversation = useChatStore((state) => state.setActiveConversation);
  const appendMessage = useChatStore((state) => state.appendMessage);
  const appendAssistantToken = useChatStore((state) => state.appendAssistantToken);
  const finalizeStreamingMessage = useChatStore((state) => state.finalizeStreamingMessage);
  const updateMessage = useChatStore((state) => state.updateMessage);
  const deleteMessage = useChatStore((state) => state.deleteMessage);
  const setConversationMessages = useChatStore((state) => state.setConversationMessages);
  const increaseVisibleCount = useChatStore((state) => state.increaseVisibleCount);
  const upsertConversationSummary = useChatStore((state) => state.upsertConversationSummary);

  const autoPlayResponses = usePreferencesStore((state) => state.voice.autoPlayResponses);
  const speechRate = usePreferencesStore((state) => state.voice.speechRate);
  const speechPitch = usePreferencesStore((state) => state.voice.speechPitch);
  const selectedVoiceName = usePreferencesStore((state) => state.voice.voiceName);
  const selectedVoiceProfileId = usePreferencesStore((state) => state.voice.voiceProfileId);

  const [composerValue, setComposerValue] = useState("");
  const [isBootstrapping, setIsBootstrapping] = useState(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showTranslationPanel, setShowTranslationPanel] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [retryPayload, setRetryPayload] = useState<{ text: string; audioBlobKey?: string } | null>(null);
  const [selectedModel, setSelectedModel] = useState("personaplex-7b-v1");
  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [titleInput, setTitleInput] = useState("");

  const stopStreamingRef = useRef<(() => void) | null>(null);
  const audioPlayerRef = useRef<AudioStreamPlayer | null>(null);
  const [isAudioPlaying, setIsAudioPlaying] = useState(false);

  useEffect(() => {
    const interval = setInterval(() => {
      const playing = audioPlayerRef.current?.isPlaying ?? false;
      if (playing !== isAudioPlaying) {
        setIsAudioPlaying(playing);
      }
    }, 200);
    return () => clearInterval(interval);
  }, [isAudioPlaying]);

  const conversationId = activeConversationId ?? params.conversationId ?? null;
  const conversation = conversationId ? conversations[conversationId] : undefined;

  const visibleMessages = useMemo(() => {
    if (!conversation) return [];
    return conversation.messages.slice(-conversation.visibleCount);
  }, [conversation]);

  useEffect(() => {
    audioPlayerRef.current = new AudioStreamPlayer();
    return () => {
      audioPlayerRef.current?.reset();
    };
  }, []);

  useEffect(() => {
    const paramConversationId = params.conversationId;
    if (paramConversationId && paramConversationId !== activeConversationId) {
      setActiveConversation(paramConversationId);
      return;
    }

    if (!activeConversationId && orderedConversationIds.length > 0) {
      setActiveConversation(orderedConversationIds[0]);
      return;
    }

    if (!activeConversationId && orderedConversationIds.length === 0) {
      const id = createConversation(createMessage("system", "How can I help you today?"));
      navigate(`/chat/${id}`, { replace: true });
    }
  }, [activeConversationId, createConversation, navigate, orderedConversationIds, params.conversationId, setActiveConversation]);

  useEffect(() => {
    let mounted = true;

    const bootstrap = async () => {
      try {
        const summaries = await listConversations(60);
        if (!mounted) return;
        summaries.forEach((summary) => {
          upsertConversationSummary({
            id: summary.conversation_id,
            title: summary.title,
            updatedAt: summary.updated_at,
          });
        });
      } catch (error) {
        const status = getErrorStatus(error);
        if (status === 401) {
          toast.error("Session expired. Please sign in again.");
        } else {
          toast.error(getErrorDetail(error) ?? "Unable to load conversation history");
        }
      } finally {
        if (mounted) {
          setIsBootstrapping(false);
        }
      }
    };

    void bootstrap();

    return () => {
      mounted = false;
    };
  }, [upsertConversationSummary]);

  useEffect(() => {
    if (!conversationId) return;
    const target = conversations[conversationId];
    if (!target || target.messages.length > 1) return;

    let mounted = true;
    setIsLoadingMessages(true);
    void (async () => {
      try {
        const messages = await getConversation(conversationId);
        if (!mounted) return;
        if (messages.length > 0) {
          setConversationMessages(conversationId, messages);
        }
      } catch {
        // Keep local fallback
      } finally {
        if (mounted) setIsLoadingMessages(false);
      }
    })();

    return () => {
      mounted = false;
    };
  }, [conversationId, conversations, setConversationMessages]);

  const preferredModels = useMemo(
    () => ({
      conversation: selectedModel,
      asr: "qwen3-asr-1.7b",
      tts: "voxtral-mini-realtime",
    }),
    [selectedModel],
  );

  const handleModelChange = useCallback(
    (nextModel: string) => {
      if (nextModel === selectedModel) return;
      if (conversation && conversation.messages.length > 1) {
        const confirmed = window.confirm(
          "Switching models mid-conversation may change tone and context behavior. Continue?",
        );
        if (!confirmed) return;
      }
      setSelectedModel(nextModel);
    },
    [conversation, selectedModel],
  );

  const speakResponse = useCallback(
    (text: string) => {
      if (!autoPlayResponses || !text.trim()) return;
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = speechRate;
      utterance.pitch = speechPitch;
      if (selectedVoiceName) {
        const voice = window.speechSynthesis
          .getVoices()
          .find((entry) => entry.name === selectedVoiceName);
        if (voice) utterance.voice = voice;
      }
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
    },
    [autoPlayResponses, selectedVoiceName, speechPitch, speechRate],
  );

  const sendMessage = useCallback(
    async (rawText: string, audioBlobKey?: string, appendUserMessage = true) => {
      const safeText = sanitizeText(rawText);
      if (!safeText) return;

      let nextConversationId = conversationId;
      if (!nextConversationId) {
        nextConversationId = createConversation();
        setActiveConversation(nextConversationId);
        navigate(`/chat/${nextConversationId}`, { replace: true });
      }

      setErrorMessage("");
      setRetryPayload(null);
      setIsSubmitting(true);

      if (appendUserMessage) {
        appendMessage(nextConversationId, createMessage("user", safeText, audioBlobKey));
      }

      const assistantMessage = createMessage("assistant", "", undefined, selectedModel);
      assistantMessage.streaming = true;
      appendMessage(nextConversationId, assistantMessage);

      let streamCompleted = false;
      let audioReceived = false;
      const requestId = crypto.randomUUID();

      const stopStream = streamConversation({
        conversationId: nextConversationId,
        requestId,
        message: safeText,
        preferredModels,
        voiceProfileId: selectedVoiceProfileId,
        switchingStrategy: "immediate",
        onEvent: (event) => {
          if (event.event === "chunk") {
            appendAssistantToken(nextConversationId as string, assistantMessage.id, event.token);
            return;
          }

          if (event.event === "audio") {
            audioReceived = true;
            void audioPlayerRef.current?.enqueue(event.chunk);
            return;
          }

          if (event.event === "end") {
            streamCompleted = true;
            finalizeStreamingMessage(nextConversationId as string, assistantMessage.id);
            const finalized = useChatStore
              .getState()
              .conversations[nextConversationId as string]
              ?.messages.find((entry) => entry.id === assistantMessage.id);
            if (finalized?.content && !audioReceived) {
              speakResponse(finalized.content);
            }
          }

          if (event.event === "error") {
            setErrorMessage(event.detail);
          }
        },
        onError: async (error) => {
          setErrorMessage(error.message || "Streaming connection error");
        },
        onClose: () => {
          stopStreamingRef.current = null;
        },
      });

      stopStreamingRef.current = stopStream;

      window.setTimeout(async () => {
        if (streamCompleted) {
          setIsSubmitting(false);
          return;
        }

        stopStream();

        try {
          const response = await sendConversationTurn({
            conversation_id: nextConversationId ?? undefined,
            message: safeText,
            preferred_models: preferredModels,
            switching_strategy: "immediate",
          });
          updateMessage(nextConversationId as string, assistantMessage.id, response.response_text);
          finalizeStreamingMessage(nextConversationId as string, assistantMessage.id);
          speakResponse(response.response_text);
        } catch (error) {
          const status = getErrorStatus(error);
          const detail = getErrorDetail(error);
          const fallbackText =
            status === 429
              ? "Rate limit reached. Please wait and retry."
              : status === 402
                ? "Billing account is not active."
                : status === 401
                  ? "Session expired. Please sign in again."
                  : detail ?? "Unable to reach backend. Please retry.";

          updateMessage(nextConversationId as string, assistantMessage.id, fallbackText);
          finalizeStreamingMessage(nextConversationId as string, assistantMessage.id);
          setErrorMessage(fallbackText);
          setRetryPayload({ text: safeText, audioBlobKey });
        } finally {
          setIsSubmitting(false);
        }
      }, 6_500);
    },
    [
      appendAssistantToken,
      appendMessage,
      conversationId,
      createConversation,
      finalizeStreamingMessage,
      navigate,
      preferredModels,
      selectedModel,
      selectedVoiceProfileId,
      setActiveConversation,
      speakResponse,
      updateMessage,
    ],
  );

  const handleRegenerateMessage = useCallback(
    (assistantMessageId: string) => {
      if (!conversation) return;
      const index = conversation.messages.findIndex((entry) => entry.id === assistantMessageId);
      if (index <= 0) {
        toast.error("No user prompt found for regeneration");
        return;
      }
      const previousUser = [...conversation.messages.slice(0, index)]
        .reverse()
        .find((entry) => entry.role === "user");
      if (!previousUser) {
        toast.error("No user prompt found for regeneration");
        return;
      }
      void sendMessage(previousUser.content, previousUser.audioBlobKey, false);
    },
    [conversation, sendMessage],
  );

  const handleStartEditTitle = useCallback(() => {
    if (!conversation) return;
    setTitleInput(conversation.title || "");
    setIsEditingTitle(true);
  }, [conversation]);

  const handleSaveTitle = useCallback(async () => {
    if (!conversationId || !titleInput.trim()) return;
    try {
      const result = await updateConversationTitle(conversationId, titleInput.trim());
      upsertConversationSummary({
        id: conversationId,
        title: result.title,
        updatedAt: result.updated_at,
      });
      setIsEditingTitle(false);
      toast.success("Title updated");
    } catch {
      toast.error("Failed to update title");
    }
  }, [conversationId, titleInput, upsertConversationSummary]);

  const handleCancelEditTitle = useCallback(() => {
    setIsEditingTitle(false);
    setTitleInput("");
  }, []);

  if (isBootstrapping) {
    return (
      <div className="flex h-full flex-col gap-3 p-4">
        <Skeleton className="h-14 w-full rounded-xl" />
        <Skeleton className="h-full w-full rounded-xl" />
        <Skeleton className="h-28 w-full rounded-xl" />
      </div>
    );
  }

  return (
    <section className="flex h-full flex-col gap-2 p-2 md:gap-3 md:p-3">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-2 rounded-xl border border-zinc-300 bg-white/90 px-2 py-2 dark:border-zinc-800 dark:bg-zinc-900/70 md:gap-3 md:px-3 md:py-2">
        <div className="flex w-full flex-col gap-2 md:flex-row md:items-start md:justify-between md:gap-3">
          <div className="flex flex-1 items-center gap-2">
            {isEditingTitle ? (
              <div className="flex flex-1 items-center gap-2">
                <Input
                  value={titleInput}
                  onChange={(e) => setTitleInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleSaveTitle();
                    if (e.key === "Escape") handleCancelEditTitle();
                  }}
                  className="h-8 flex-1"
                  autoFocus
                />
                <Button size="sm" onClick={handleSaveTitle}>Save</Button>
                <Button size="sm" variant="secondary" onClick={handleCancelEditTitle}>Cancel</Button>
              </div>
            ) : (
              <>
                <h1 className="flex-1 truncate text-lg font-semibold text-zinc-900 dark:text-zinc-100">
                  {conversation?.title || "Untitled conversation"}
                </h1>
                <Button size="sm" variant="ghost" onClick={handleStartEditTitle} aria-label="Edit title">
                  <Pencil className="h-4 w-4" />
                </Button>
              </>
            )}
          </div>
          <div className="w-full max-w-xs">
            <ModelSelector value={selectedModel} onChange={handleModelChange} disabled={isSubmitting} />
          </div>
          <p className="pt-1 text-sm text-zinc-700 dark:text-zinc-300">{errorMessage || "Realtime streaming ready"}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant={showTranslationPanel ? "default" : "secondary"}
            size="sm"
            onClick={() => setShowTranslationPanel((prev) => !prev)}
          >
            <Languages className="mr-1 h-4 w-4" /> Translate
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              if (!conversation) return;
              downloadJsonFile(`conversation-${conversation.id}.json`, conversation);
            }}
          >
            <FileJson className="mr-1 h-4 w-4" /> JSON
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              if (!conversation) return;
              const text = conversation.messages
                .map((entry) => `${entry.role}${entry.modelId ? ` [${entry.modelId}]` : ""}: ${entry.content}`)
                .join("\n\n");
              downloadTextFile(`conversation-${conversation.id}.txt`, text);
            }}
          >
            <Download className="mr-1 h-4 w-4" /> Text
          </Button>
          {retryPayload ? (
            <>
              <Button
                size="sm"
                onClick={() => {
                  void sendMessage(retryPayload.text, retryPayload.audioBlobKey, true);
                }}
              >
                <RefreshCw className="mr-1 h-4 w-4" /> Retry
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSelectedModel("gpt-3.5-turbo");
                  void sendMessage(retryPayload.text, retryPayload.audioBlobKey, true);
                }}
              >
                Retry on GPT-3.5
              </Button>
            </>
          ) : null}
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin text-zinc-500 dark:text-zinc-400" /> : null}
        </div>
      </div>

      {showTranslationPanel ? (
        <TranslationPanel
          initialText={composerValue}
          disabled={isSubmitting}
          onApplyTranslatedText={(value) => {
            setComposerValue(value);
            setShowTranslationPanel(false);
            toast.success("Translated text inserted into composer");
          }}
        />
      ) : null}

      {conversation && conversation.visibleCount < conversation.messages.length ? (
        <div className="mx-auto w-full max-w-3xl">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => increaseVisibleCount(conversation.id, 20)}
            aria-label="Load older messages"
          >
            Load older messages
          </Button>
        </div>
      ) : null}

      <MessageList
        messages={visibleMessages}
        isLoading={isLoadingMessages}
        onEditMessage={(messageId, content) => {
          if (!conversation) return;
          updateMessage(conversation.id, messageId, sanitizeText(content));
        }}
        onRegenerateMessage={handleRegenerateMessage}
        onDeleteMessage={(messageId) => {
          if (!conversation) return;
          deleteMessage(conversation.id, messageId);
        }}
      />

      <AudioPlaybackBar player={audioPlayerRef.current} visible={(isSubmitting || isAudioPlaying) && !!selectedVoiceProfileId} />

      <Composer
        value={composerValue}
        onChange={setComposerValue}
        disabled={isSubmitting}
        onSubmit={(value, audioBlobKey) => {
          setComposerValue("");
          void sendMessage(value, audioBlobKey, true);
        }}
      />
    </section>
  );
}
