import { useState, useEffect, useRef } from "react";
import { Send, Mic, Loader2, Copy, Trash2, RefreshCw, Download } from "lucide-react";
import toast from "react-hot-toast";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { VoiceRecorder } from "@/components/voice/VoiceRecorder";
import { VoicePlayer } from "@/components/voice/VoicePlayer";
import { voiceService } from "@/services/voiceService";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  audioUrl?: string;
}

interface Conversation {
  conversationId: string;
  title: string;
  updatedAt: string;
}

export function ChatPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentConversationId, setCurrentConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputText, setInputText] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [showVoiceRecorder, setShowVoiceRecorder] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const loadConversations = async () => {
    try {
      const convos = await voiceService.listConversations(50);
      setConversations(convos);
    } catch (error) {
      console.error("Failed to load conversations:", error);
    }
  };

  const loadConversation = async (conversationId: string) => {
    try {
      const conversation = await voiceService.getConversation(conversationId);
      setCurrentConversationId(conversationId);
      setMessages(
        conversation.turns.map((turn, idx) => ({
          id: `${conversationId}-${idx}`,
          role: turn.role as "user" | "assistant",
          content: turn.text,
          timestamp: turn.timestamp,
        }))
      );
    } catch (error) {
      console.error("Failed to load conversation:", error);
      toast.error("Failed to load conversation");
    }
  };

  const createNewConversation = () => {
    const newId = `conv-${Date.now()}`;
    setCurrentConversationId(newId);
    setMessages([]);
  };

  const sendMessage = async (text: string) => {
    if (!text.trim()) return;

    const conversationId = currentConversationId || `conv-${Date.now()}`;
    if (!currentConversationId) {
      setCurrentConversationId(conversationId);
    }

    const userMessage: Message = {
      id: `msg-${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputText("");
    setIsProcessing(true);

    try {
      const response = await voiceService.sendMessage(conversationId, text);

      const assistantMessage: Message = {
        id: `msg-${Date.now()}-assistant`,
        role: "assistant",
        content: response.responseText,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);

      // Synthesize speech for assistant response
      try {
        const audioBlob = await voiceService.synthesize(response.responseText);
        const audioUrl = URL.createObjectURL(audioBlob);
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMessage.id ? { ...msg, audioUrl } : msg
          )
        );
      } catch (audioError) {
        console.error("Failed to synthesize speech:", audioError);
      }

      // Reload conversations list
      await loadConversations();
    } catch (error) {
      console.error("Failed to send message:", error);
      toast.error(error instanceof Error ? error.message : "Failed to send message");
    } finally {
      setIsProcessing(false);
    }
  };

  const handleTextSubmit = () => {
    sendMessage(inputText);
  };

  const handleVoiceRecordingComplete = async (audioBlob: Blob) => {
    setShowVoiceRecorder(false);
    setIsProcessing(true);

    try {
      // Transcribe audio
      toast.loading("Transcribing...", { id: "voice-processing" });
      const transcription = await voiceService.transcribe(audioBlob);

      // Send transcribed text
      toast.loading("Generating response...", { id: "voice-processing" });
      await sendMessage(transcription.text);

      toast.success("Complete!", { id: "voice-processing" });
    } catch (error) {
      console.error("Failed to process voice input:", error);
      toast.error(error instanceof Error ? error.message : "Failed to process voice input", {
        id: "voice-processing",
      });
    } finally {
      setIsProcessing(false);
    }
  };

  const copyMessage = (content: string) => {
    navigator.clipboard.writeText(content);
    toast.success("Copied to clipboard");
  };

  const regenerateMessage = async (messageId: string) => {
    const messageIndex = messages.findIndex((m) => m.id === messageId);
    if (messageIndex === -1 || messageIndex === 0) return;

    const previousMessage = messages[messageIndex - 1];
    if (previousMessage.role !== "user") return;

    // Remove the assistant message and regenerate
    setMessages((prev) => prev.filter((m) => m.id !== messageId));
    await sendMessage(previousMessage.content);
  };

  const deleteMessage = (messageId: string) => {
    setMessages((prev) => prev.filter((m) => m.id !== messageId));
    toast.success("Message deleted");
  };

  const deleteConversation = async (conversationId: string) => {
    try {
      await voiceService.deleteConversation(conversationId);
      setConversations((prev) => prev.filter((c) => c.conversationId !== conversationId));
      if (currentConversationId === conversationId) {
        setCurrentConversationId(null);
        setMessages([]);
      }
      toast.success("Conversation deleted");
    } catch (error) {
      console.error("Failed to delete conversation:", error);
      toast.error("Failed to delete conversation");
    }
  };

  const exportConversation = () => {
    const content = messages
      .map((msg) => `${msg.role.toUpperCase()}: ${msg.content}`)
      .join("\n\n");
    const blob = new Blob([content], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `conversation-${currentConversationId}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast.success("Conversation exported");
  };

  return (
    <div className="flex h-screen bg-zinc-50 dark:bg-zinc-900">
      {/* Sidebar */}
      <div className="w-80 bg-white dark:bg-zinc-800 border-r border-zinc-200 dark:border-zinc-700 flex flex-col">
        <div className="p-4 border-b border-zinc-200 dark:border-zinc-700">
          <Button onClick={createNewConversation} className="w-full">
            New Conversation
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-2">
          {conversations.length === 0 ? (
            <div className="text-center text-sm text-zinc-500 dark:text-zinc-400 py-8">
              No conversations yet
            </div>
          ) : (
            conversations.map((convo) => (
              <div
                key={convo.conversationId}
                className={`p-3 rounded-lg cursor-pointer transition-colors group ${
                  currentConversationId === convo.conversationId
                    ? "bg-purple-50 dark:bg-purple-900/20 border border-purple-200 dark:border-purple-800"
                    : "hover:bg-zinc-100 dark:hover:bg-zinc-700"
                }`}
                onClick={() => loadConversation(convo.conversationId)}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="font-medium text-sm text-zinc-900 dark:text-white truncate">
                      {convo.title}
                    </div>
                    <div className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
                      {new Date(convo.updatedAt).toLocaleDateString()}
                    </div>
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteConversation(convo.conversationId);
                    }}
                    className="opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <div className="bg-white dark:bg-zinc-800 border-b border-zinc-200 dark:border-zinc-700 p-4 flex items-center justify-between">
          <h1 className="text-xl font-semibold text-zinc-900 dark:text-white">
            {currentConversationId ? "Conversation" : "Select or start a conversation"}
          </h1>
          {currentConversationId && messages.length > 0 && (
            <Button size="sm" variant="outline" onClick={exportConversation}>
              <Download className="w-4 h-4 mr-2" />
              Export
            </Button>
          )}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center">
                <div className="text-6xl mb-4">💬</div>
                <h2 className="text-2xl font-semibold text-zinc-900 dark:text-white mb-2">
                  Start a conversation
                </h2>
                <p className="text-zinc-600 dark:text-zinc-400">
                  Type a message or use voice input to begin
                </p>
              </div>
            </div>
          ) : (
            messages.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-2xl rounded-lg p-4 ${
                    message.role === "user"
                      ? "bg-purple-600 text-white"
                      : "bg-white dark:bg-zinc-800 text-zinc-900 dark:text-white border border-zinc-200 dark:border-zinc-700"
                  }`}
                >
                  <div className="whitespace-pre-wrap">{message.content}</div>

                  {message.audioUrl && message.role === "assistant" && (
                    <div className="mt-3">
                      <VoicePlayer audioUrl={message.audioUrl} showDownload={false} />
                    </div>
                  )}

                  <div className="flex items-center justify-between mt-3 pt-3 border-t border-zinc-200 dark:border-zinc-700">
                    <div className="text-xs opacity-70">
                      {new Date(message.timestamp).toLocaleTimeString()}
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => copyMessage(message.content)}
                        className="h-6 w-6 p-0"
                      >
                        <Copy className="w-3 h-3" />
                      </Button>
                      {message.role === "assistant" && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => regenerateMessage(message.id)}
                          className="h-6 w-6 p-0"
                        >
                          <RefreshCw className="w-3 h-3" />
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => deleteMessage(message.id)}
                        className="h-6 w-6 p-0"
                      >
                        <Trash2 className="w-3 h-3" />
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="bg-white dark:bg-zinc-800 border-t border-zinc-200 dark:border-zinc-700 p-4">
          {showVoiceRecorder ? (
            <div className="flex flex-col items-center gap-4">
              <VoiceRecorder
                onRecordingComplete={handleVoiceRecordingComplete}
                onRecordingStart={() => setIsRecording(true)}
                onRecordingStop={() => setIsRecording(false)}
              />
              <Button
                variant="outline"
                onClick={() => setShowVoiceRecorder(false)}
                disabled={isRecording}
              >
                Cancel
              </Button>
            </div>
          ) : (
            <div className="flex gap-3">
              <Button
                size="lg"
                variant="outline"
                onClick={() => setShowVoiceRecorder(true)}
                disabled={isProcessing}
                className="shrink-0"
              >
                <Mic className="w-5 h-5" />
              </Button>

              <Textarea
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Type your message..."
                className="flex-1 min-h-[60px] max-h-[200px] resize-none"
                disabled={isProcessing}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleTextSubmit();
                  }
                }}
              />

              <Button
                size="lg"
                onClick={handleTextSubmit}
                disabled={!inputText.trim() || isProcessing}
                className="shrink-0"
              >
                {isProcessing ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Send className="w-5 h-5" />
                )}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
