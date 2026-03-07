import { useState, useEffect } from "react";
import { Sparkles, Send, Loader2 } from "lucide-react";
import toast from "react-hot-toast";

import { VoiceRecorder } from "@/components/voice/VoiceRecorder";
import { VoicePlayer } from "@/components/voice/VoicePlayer";
import { AudioVisualizer } from "@/components/voice/AudioVisualizer";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { voiceService } from "@/services/voiceService";

interface VoiceEffect {
  type: string;
  description: string;
  params: Record<string, unknown>;
}

interface Template {
  template_id: string;
  name: string;
  description: string;
  category: string;
  system_prompt: string;
  starter_messages: string[];
}

interface ConversationTurn {
  role: "user" | "assistant";
  text: string;
  timestamp: string;
  audioUrl?: string;
}

export function VoicePlayground() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [selectedTemplate, setSelectedTemplate] = useState<Template | null>(null);
  const [effects, setEffects] = useState<VoiceEffect[]>([]);
  const [selectedEffects, setSelectedEffects] = useState<string[]>([]);
  const [conversationId] = useState<string>(() => `conv-${Date.now()}`);
  const [conversationHistory, setConversationHistory] = useState<ConversationTurn[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [textInput, setTextInput] = useState("");
  const [responseAudioBlob, setResponseAudioBlob] = useState<Blob | null>(null);
  const [transcription, setTranscription] = useState("");

  useEffect(() => {
    loadTemplates();
    loadEffects();
  }, []);

  const loadTemplates = async () => {
    try {
      const response = await fetch("http://localhost:8800/v1/templates");
      const data = await response.json();
      setTemplates(data.templates);
    } catch (error) {
      console.error("Failed to load templates:", error);
      toast.error("Failed to load templates");
    }
  };

  const loadEffects = async () => {
    try {
      const response = await fetch("http://localhost:8700/v1/effects");
      const data = await response.json();
      setEffects(data.effects);
    } catch (error) {
      console.error("Failed to load effects:", error);
    }
  };

  const toggleEffect = (effectType: string) => {
    setSelectedEffects((prev) =>
      prev.includes(effectType) ? prev.filter((e) => e !== effectType) : [...prev, effectType]
    );
  };

  const handleRecordingComplete = async (blob: Blob, duration: number) => {
    toast.success(`Recording complete (${duration}s)`);

    // Auto-process voice input
    await processVoiceInput(blob);
  };

  const processVoiceInput = async (blob: Blob) => {
    setIsProcessing(true);
    setTranscription("");
    setResponseAudioBlob(null);

    try {
      // Step 1: Transcribe
      toast.loading("Transcribing audio...", { id: "processing" });
      const transcriptionResult = await voiceService.transcribe(blob);
      setTranscription(transcriptionResult.text);

      // Add user turn to history
      setConversationHistory((prev) => [
        ...prev,
        {
          role: "user",
          text: transcriptionResult.text,
          timestamp: new Date().toISOString(),
        },
      ]);

      // Step 2: Get AI response
      toast.loading("Generating response...", { id: "processing" });
      const response = await voiceService.sendMessage(conversationId, transcriptionResult.text);

      // Add assistant turn to history
      setConversationHistory((prev) => [
        ...prev,
        {
          role: "assistant",
          text: response.responseText,
          timestamp: new Date().toISOString(),
        },
      ]);

      // Step 3: Synthesize speech
      toast.loading("Synthesizing speech...", { id: "processing" });
      const audioResponse = await voiceService.synthesize(response.responseText);
      setResponseAudioBlob(audioResponse);

      toast.success("Complete!", { id: "processing" });
    } catch (error) {
      console.error("Failed to process voice input:", error);
      toast.error(error instanceof Error ? error.message : "Processing failed", {
        id: "processing",
      });
    } finally {
      setIsProcessing(false);
    }
  };

  const handleTextSubmit = async () => {
    if (!textInput.trim()) return;

    const message = textInput.trim();
    setTextInput("");
    setIsProcessing(true);

    try {
      // Add user turn
      setConversationHistory((prev) => [
        ...prev,
        {
          role: "user",
          text: message,
          timestamp: new Date().toISOString(),
        },
      ]);

      // Get AI response
      const response = await voiceService.sendMessage(conversationId, message);

      // Add assistant turn
      setConversationHistory((prev) => [
        ...prev,
        {
          role: "assistant",
          text: response.responseText,
          timestamp: new Date().toISOString(),
        },
      ]);

      // Synthesize speech
      const audioResponse = await voiceService.synthesize(response.responseText);
      setResponseAudioBlob(audioResponse);

      toast.success("Response generated!");
    } catch (error) {
      console.error("Failed to send message:", error);
      toast.error(error instanceof Error ? error.message : "Failed to send message");
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-purple-50 to-blue-50 dark:from-gray-900 dark:to-gray-800 p-6">
      <div className="max-w-7xl mx-auto">
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-2 flex items-center gap-3">
            <Sparkles className="w-10 h-10 text-purple-600" />
            Voice Playground
          </h1>
          <p className="text-gray-600 dark:text-gray-400">
            Experiment with voice templates, effects, and AI conversations
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Templates Section */}
          <div className="lg:col-span-1 bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
            <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
              Conversation Templates
            </h2>
            <div className="space-y-3 max-h-[600px] overflow-y-auto">
              {templates.length === 0 ? (
                <div className="text-sm text-gray-500 dark:text-gray-400 text-center py-8">
                  No templates available
                </div>
              ) : (
                templates.map((template) => (
                  <button
                    key={template.template_id}
                    onClick={() => setSelectedTemplate(template)}
                    className={`w-full text-left p-4 rounded-lg border-2 transition-all ${
                      selectedTemplate?.template_id === template.template_id
                        ? "border-purple-500 bg-purple-50 dark:bg-purple-900/20"
                        : "border-gray-200 dark:border-gray-700 hover:border-purple-300"
                    }`}
                  >
                    <div className="font-medium text-gray-900 dark:text-white">
                      {template.name}
                    </div>
                    <div className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                      {template.description}
                    </div>
                    <div className="text-xs text-purple-600 dark:text-purple-400 mt-2">
                      {template.category}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>

          {/* Main Playground */}
          <div className="lg:col-span-2 space-y-6">
            {/* Voice Recording Section */}
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                Voice Recording
              </h2>
              <VoiceRecorder
                onRecordingComplete={handleRecordingComplete}
                maxDuration={300}
                className="mb-4"
              />
              {transcription && (
                <div className="mt-4 p-4 bg-blue-50 dark:bg-blue-900/20 rounded-lg">
                  <div className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                    Transcription:
                  </div>
                  <div className="text-gray-900 dark:text-white">{transcription}</div>
                </div>
              )}
            </div>

            {/* Voice Playback Section */}
            {responseAudioBlob && (
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                  AI Response
                </h2>
                <VoicePlayer audioBlob={responseAudioBlob} autoPlay showDownload />
                <AudioVisualizer isActive={false} className="mt-4" />
              </div>
            )}

            {/* Text Input Fallback */}
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
              <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                Text Input
              </h2>
              <div className="flex gap-3">
                <Textarea
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  placeholder="Type your message here..."
                  className="flex-1 min-h-[100px]"
                  disabled={isProcessing}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleTextSubmit();
                    }
                  }}
                />
                <Button
                  onClick={handleTextSubmit}
                  disabled={!textInput.trim() || isProcessing}
                  size="lg"
                  className="self-end"
                >
                  {isProcessing ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Send className="w-5 h-5" />
                  )}
                </Button>
              </div>
            </div>

            {/* Conversation History */}
            {conversationHistory.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                  Conversation History
                </h2>
                <div className="space-y-4 max-h-[400px] overflow-y-auto">
                  {conversationHistory.map((turn, idx) => (
                    <div
                      key={idx}
                      className={`p-4 rounded-lg ${
                        turn.role === "user"
                          ? "bg-purple-50 dark:bg-purple-900/20 ml-8"
                          : "bg-blue-50 dark:bg-blue-900/20 mr-8"
                      }`}
                    >
                      <div className="text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">
                        {turn.role === "user" ? "You" : "AI Assistant"}
                      </div>
                      <div className="text-gray-900 dark:text-white">{turn.text}</div>
                      <div className="text-xs text-gray-500 dark:text-gray-400 mt-2">
                        {new Date(turn.timestamp).toLocaleTimeString()}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Voice Effects */}
            {effects.length > 0 && (
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                  Voice Effects
                </h2>
                <div className="grid grid-cols-2 gap-3">
                  {effects.map((effect) => (
                    <button
                      key={effect.type}
                      onClick={() => toggleEffect(effect.type)}
                      className={`p-4 rounded-lg border-2 text-left transition-all ${
                        selectedEffects.includes(effect.type)
                          ? "border-blue-500 bg-blue-50 dark:bg-blue-900/20"
                          : "border-gray-200 dark:border-gray-700 hover:border-blue-300"
                      }`}
                    >
                      <div className="font-medium text-gray-900 dark:text-white capitalize">
                        {effect.type.replace(/_/g, " ")}
                      </div>
                      <div className="text-xs text-gray-600 dark:text-gray-400 mt-1">
                        {effect.description}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Template Preview */}
            {selectedTemplate && (
              <div className="bg-white dark:bg-gray-800 rounded-xl shadow-lg p-6">
                <h2 className="text-xl font-semibold mb-4 text-gray-900 dark:text-white">
                  Template Preview
                </h2>
                <div className="space-y-4">
                  <div>
                    <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                      System Prompt
                    </label>
                    <div className="mt-1 p-3 bg-gray-50 dark:bg-gray-900 rounded-lg text-sm text-gray-700 dark:text-gray-300">
                      {selectedTemplate.system_prompt}
                    </div>
                  </div>
                  {selectedTemplate.starter_messages.length > 0 && (
                    <div>
                      <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                        Starter Messages
                      </label>
                      <div className="mt-1 space-y-2">
                        {selectedTemplate.starter_messages.map((msg, idx) => (
                          <div
                            key={idx}
                            className="p-3 bg-purple-50 dark:bg-purple-900/20 rounded-lg text-sm text-gray-700 dark:text-gray-300"
                          >
                            {msg}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
