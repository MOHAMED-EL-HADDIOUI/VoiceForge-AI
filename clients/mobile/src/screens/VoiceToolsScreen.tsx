import { useCallback, useEffect, useRef, useState } from "react";
import { Audio } from "expo-av";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import type { ClonedVoice } from "@voiceforge/sdk";

import { useToast } from "../components/ToastProvider";
import {
  cloneVoice,
  deleteClonedVoice,
  detectLanguage,
  listClonedVoices,
  listTranslationLanguages,
  synthesizeWithClonedVoice,
  translateText,
} from "../services/voiceforge";

const DEMO_VOICE_SAMPLE_B64 = "UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA=";

type NoticeTone = "info" | "success" | "error";

type TranslationAction = "detect" | "translate" | null;

export function VoiceToolsScreen() {
  const { showToast } = useToast();
  const [status, setStatus] = useState("Ready");

  const [translationInput, setTranslationInput] = useState("");
  const [sourceLang, setSourceLang] = useState("auto");
  const [targetLang, setTargetLang] = useState("en");
  const [detectedLang, setDetectedLang] = useState("");
  const [translationOutput, setTranslationOutput] = useState("");
  const [languagesSummary, setLanguagesSummary] = useState("");
  const [isTranslating, setIsTranslating] = useState(false);
  const [translationAction, setTranslationAction] = useState<TranslationAction>(null);

  const [cloneDisplayName, setCloneDisplayName] = useState("Mobile Voice");
  const [cloneLanguage, setCloneLanguage] = useState("en");
  const [cloneSampleBase64, setCloneSampleBase64] = useState("");
  const [voices, setVoices] = useState<ClonedVoice[]>([]);
  const [selectedVoiceId, setSelectedVoiceId] = useState("");
  const [voiceSynthesisText, setVoiceSynthesisText] = useState("Hello from VoiceForge mobile.");
  const [isRefreshingVoices, setIsRefreshingVoices] = useState(false);
  const [isCloning, setIsCloning] = useState(false);
  const [isSynthesizing, setIsSynthesizing] = useState(false);

  const synthSoundRef = useRef<Audio.Sound | null>(null);

  const notify = useCallback(
    (message: string, tone: NoticeTone = "info") => {
      setStatus(message);
      showToast({ message, tone });
    },
    [showToast],
  );

  const refreshVoices = useCallback(
    async (notifyOnSuccess = false) => {
      setIsRefreshingVoices(true);
      try {
        const response = await listClonedVoices();
        setVoices(response.items);
        setSelectedVoiceId((current) => current || response.items[0]?.voice_id || "");
        const message =
          response.items.length > 0
            ? `Loaded ${response.items.length} cloned voice(s)`
            : "No cloned voices found";
        setStatus(message);
        if (notifyOnSuccess) {
          showToast({ message, tone: "info" });
        }
      } catch (error) {
        notify(error instanceof Error ? error.message : "Failed to load voices", "error");
      } finally {
        setIsRefreshingVoices(false);
      }
    },
    [notify, showToast],
  );

  useEffect(() => {
    void (async () => {
      await refreshVoices();
      try {
        const supported = await listTranslationLanguages();
        const names = Object.entries(supported.languages)
          .slice(0, 6)
          .map(([code, name]) => `${name} (${code})`);
        setLanguagesSummary(`${supported.count} available: ${names.join(", ")}`);
      } catch {
        setLanguagesSummary("Language list unavailable");
      }
    })();
  }, [refreshVoices]);

  useEffect(
    () => () => {
      const sound = synthSoundRef.current;
      if (sound) {
        void sound.unloadAsync();
      }
    },
    [],
  );

  const handleDetectLanguage = useCallback(async () => {
    const text = translationInput.trim();
    if (!text) {
      notify("Enter text to detect language", "error");
      return;
    }
    setIsTranslating(true);
    setTranslationAction("detect");
    try {
      const detection = await detectLanguage({ text });
      setDetectedLang(detection.language);
      notify(
        `Detected ${detection.language.toUpperCase()} (${Math.round(detection.confidence * 100)}%)`,
        "success",
      );
    } catch (error) {
      notify(error instanceof Error ? error.message : "Detection failed", "error");
    } finally {
      setTranslationAction(null);
      setIsTranslating(false);
    }
  }, [notify, translationInput]);

  const handleTranslate = useCallback(async () => {
    const text = translationInput.trim();
    if (!text) {
      notify("Enter text to translate", "error");
      return;
    }
    if (!targetLang.trim()) {
      notify("Target language is required", "error");
      return;
    }
    setIsTranslating(true);
    setTranslationAction("translate");
    try {
      let resolvedSource = sourceLang.trim().toLowerCase();
      if (!resolvedSource || resolvedSource === "auto") {
        const detection = await detectLanguage({ text });
        resolvedSource = detection.language;
        setDetectedLang(detection.language);
      }
      const translated = await translateText({
        text,
        source_lang: resolvedSource,
        target_lang: targetLang.trim().toLowerCase(),
        preserve_formatting: true,
      });
      setTranslationOutput(translated.translated_text);
      notify(
        `Translated ${translated.source_lang.toUpperCase()} -> ${translated.target_lang.toUpperCase()}`,
        "success",
      );
    } catch (error) {
      notify(error instanceof Error ? error.message : "Translation failed", "error");
    } finally {
      setTranslationAction(null);
      setIsTranslating(false);
    }
  }, [notify, sourceLang, targetLang, translationInput]);

  const handleCloneVoice = useCallback(async () => {
    const displayName = cloneDisplayName.trim();
    const sample = cloneSampleBase64.trim();
    if (!displayName) {
      notify("Clone display name is required", "error");
      return;
    }
    if (!sample) {
      notify("Voice sample base64 is required", "error");
      return;
    }
    setIsCloning(true);
    try {
      const created = await cloneVoice({
        display_name: displayName,
        language: cloneLanguage.trim() || "en",
        audio_base64: sample,
      });
      setSelectedVoiceId(created.voice_id);
      notify(`Voice cloned: ${created.voice_id}`, "success");
      await refreshVoices();
    } catch (error) {
      notify(error instanceof Error ? error.message : "Voice cloning failed", "error");
    } finally {
      setIsCloning(false);
    }
  }, [cloneDisplayName, cloneLanguage, cloneSampleBase64, notify, refreshVoices]);

  const handleDeleteVoice = useCallback(
    async (voiceId: string) => {
      try {
        const deleted = await deleteClonedVoice(voiceId);
        if (deleted.ok) {
          if (selectedVoiceId === voiceId) {
            setSelectedVoiceId("");
          }
          notify(`Deleted voice ${voiceId}`, "success");
          await refreshVoices();
        }
      } catch (error) {
        notify(error instanceof Error ? error.message : "Voice deletion failed", "error");
      }
    },
    [notify, refreshVoices, selectedVoiceId],
  );

  const handleSynthesize = useCallback(async () => {
    const voiceId = selectedVoiceId.trim();
    const text = voiceSynthesisText.trim();
    if (!voiceId) {
      notify("Select a cloned voice first", "error");
      return;
    }
    if (!text) {
      notify("Enter synthesis text", "error");
      return;
    }
    setIsSynthesizing(true);
    try {
      const response = await synthesizeWithClonedVoice(voiceId, {
        text,
        speed: 1,
        pitch: 1,
      });

      if (synthSoundRef.current) {
        await synthSoundRef.current.unloadAsync();
      }

      const mimeType = response.audio_format.toLowerCase() === "wav" ? "audio/wav" : "audio/mpeg";
      const uri = `data:${mimeType};base64,${response.audio_b64}`;
      const { sound } = await Audio.Sound.createAsync({ uri }, { shouldPlay: true });
      synthSoundRef.current = sound;
      sound.setOnPlaybackStatusUpdate((playbackStatus) => {
        if (!playbackStatus.isLoaded) {
          return;
        }
        if (playbackStatus.didJustFinish) {
          notify("Synthesis playback complete", "success");
        }
      });
      notify(`Synthesized ${voiceId}`, "success");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Voice synthesis failed", "error");
    } finally {
      setIsSynthesizing(false);
    }
  }, [notify, selectedVoiceId, voiceSynthesisText]);

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      <Text style={styles.header}>Language & Voice Tools</Text>
      <Text style={styles.status}>{status}</Text>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Translation</Text>
        <TextInput
          style={styles.textArea}
          value={translationInput}
          onChangeText={setTranslationInput}
          placeholder="Text for detect/translate..."
          placeholderTextColor="#6f86ab"
          multiline
        />
        <View style={styles.row}>
          <TextInput
            style={styles.input}
            value={sourceLang}
            onChangeText={setSourceLang}
            placeholder="Source (auto/en/fr)"
            placeholderTextColor="#6f86ab"
          />
          <TextInput
            style={styles.input}
            value={targetLang}
            onChangeText={setTargetLang}
            placeholder="Target (en/es/fr)"
            placeholderTextColor="#6f86ab"
          />
        </View>
        <View style={styles.row}>
          <Pressable
            style={({ pressed }) => [
              styles.button,
              pressed && styles.buttonPressed,
              isTranslating && styles.buttonDisabled,
            ]}
            disabled={isTranslating}
            onPress={() => {
              void handleDetectLanguage();
            }}
          >
            {translationAction === "detect" ? (
              <ActivityIndicator size="small" color="#ffffff" />
            ) : (
              <Text style={styles.buttonText}>Detect</Text>
            )}
          </Pressable>
          <Pressable
            style={({ pressed }) => [
              styles.button,
              pressed && styles.buttonPressed,
              isTranslating && styles.buttonDisabled,
            ]}
            disabled={isTranslating}
            onPress={() => {
              void handleTranslate();
            }}
          >
            {translationAction === "translate" ? (
              <ActivityIndicator size="small" color="#ffffff" />
            ) : (
              <Text style={styles.buttonText}>Translate</Text>
            )}
          </Pressable>
        </View>
        {detectedLang ? <Text style={styles.meta}>Detected: {detectedLang.toUpperCase()}</Text> : null}
        {translationOutput ? <Text style={styles.output}>{translationOutput}</Text> : null}
        {languagesSummary ? <Text style={styles.meta}>{languagesSummary}</Text> : null}
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Voice Cloning</Text>
        <TextInput
          style={styles.input}
          value={cloneDisplayName}
          onChangeText={setCloneDisplayName}
          placeholder="Clone display name"
          placeholderTextColor="#6f86ab"
        />
        <TextInput
          style={styles.input}
          value={cloneLanguage}
          onChangeText={setCloneLanguage}
          placeholder="Clone language code (en)"
          placeholderTextColor="#6f86ab"
        />
        <TextInput
          style={styles.textArea}
          value={cloneSampleBase64}
          onChangeText={setCloneSampleBase64}
          placeholder="Voice sample base64..."
          placeholderTextColor="#6f86ab"
          multiline
        />
        <View style={styles.row}>
          <Pressable
            style={({ pressed }) => [styles.secondaryButton, pressed && styles.buttonPressed]}
            onPress={() => setCloneSampleBase64(DEMO_VOICE_SAMPLE_B64)}
          >
            <Text style={styles.secondaryButtonText}>Use Demo Sample</Text>
          </Pressable>
          <Pressable
            style={({ pressed }) => [
              styles.button,
              pressed && styles.buttonPressed,
              isCloning && styles.buttonDisabled,
            ]}
            disabled={isCloning}
            onPress={() => {
              void handleCloneVoice();
            }}
          >
            {isCloning ? (
              <ActivityIndicator size="small" color="#ffffff" />
            ) : (
              <Text style={styles.buttonText}>Clone Voice</Text>
            )}
          </Pressable>
        </View>
        <Pressable
          style={({ pressed }) => [
            styles.secondaryButton,
            pressed && styles.buttonPressed,
            isRefreshingVoices && styles.buttonDisabled,
          ]}
          disabled={isRefreshingVoices}
          onPress={() => {
            void refreshVoices(true);
          }}
        >
          {isRefreshingVoices ? (
            <ActivityIndicator size="small" color="#c7d6f1" />
          ) : (
            <Text style={styles.secondaryButtonText}>Refresh Voices</Text>
          )}
        </Pressable>

        <View style={styles.voiceList}>
          {voices.map((voice) => (
            <View key={voice.voice_id} style={styles.voiceRow}>
              <Pressable
                style={({ pressed }) => [
                  styles.voiceSelect,
                  selectedVoiceId === voice.voice_id && styles.voiceSelectActive,
                  pressed && styles.buttonPressed,
                ]}
                onPress={() => setSelectedVoiceId(voice.voice_id)}
              >
                <Text style={styles.voiceText}>
                  {voice.display_name} ({voice.language}) - {voice.voice_id}
                </Text>
              </Pressable>
              <Pressable
                style={({ pressed }) => [styles.deleteButton, pressed && styles.buttonPressed]}
                onPress={() => {
                  void handleDeleteVoice(voice.voice_id);
                }}
              >
                <Text style={styles.deleteButtonText}>Delete</Text>
              </Pressable>
            </View>
          ))}
          {voices.length === 0 ? <Text style={styles.meta}>No voices cloned yet.</Text> : null}
        </View>

        <TextInput
          style={styles.input}
          value={voiceSynthesisText}
          onChangeText={setVoiceSynthesisText}
          placeholder="Text to synthesize"
          placeholderTextColor="#6f86ab"
        />
        <Pressable
          style={({ pressed }) => [
            styles.button,
            pressed && styles.buttonPressed,
            isSynthesizing && styles.buttonDisabled,
          ]}
          disabled={isSynthesizing}
          onPress={() => {
            void handleSynthesize();
          }}
        >
          {isSynthesizing ? (
            <ActivityIndicator size="small" color="#ffffff" />
          ) : (
            <Text style={styles.buttonText}>Synthesize Selected Voice</Text>
          )}
        </Pressable>
      </View>
    </ScrollView>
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
    fontSize: 18,
  },
  status: {
    color: "#90a9cf",
    fontSize: 12,
    marginBottom: 4,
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
  textArea: {
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    color: "#e8f0ff",
    backgroundColor: "#13213a",
    paddingHorizontal: 10,
    paddingVertical: 8,
    minHeight: 80,
    textAlignVertical: "top",
    fontSize: 12,
  },
  row: {
    flexDirection: "row",
    gap: 8,
  },
  button: {
    flex: 1,
    borderRadius: 8,
    backgroundColor: "#2f6df6",
    paddingVertical: 9,
    alignItems: "center",
  },
  buttonPressed: {
    opacity: 0.82,
  },
  buttonDisabled: {
    opacity: 0.45,
  },
  buttonText: {
    color: "#ffffff",
    fontSize: 12,
    fontWeight: "700",
  },
  secondaryButton: {
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    backgroundColor: "#13213a",
    paddingVertical: 9,
    alignItems: "center",
  },
  secondaryButtonText: {
    color: "#c7d6f1",
    fontSize: 12,
    fontWeight: "600",
  },
  meta: {
    color: "#8aa3cc",
    fontSize: 11,
  },
  output: {
    color: "#deecff",
    fontSize: 12,
    lineHeight: 17,
  },
  voiceList: {
    gap: 6,
  },
  voiceRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  voiceSelect: {
    flex: 1,
    borderWidth: 1,
    borderColor: "#2f3f5f",
    borderRadius: 8,
    backgroundColor: "#13213a",
    paddingVertical: 8,
    paddingHorizontal: 10,
  },
  voiceSelectActive: {
    borderColor: "#2f6df6",
    backgroundColor: "#1a2c4f",
  },
  voiceText: {
    color: "#d5e4ff",
    fontSize: 11,
    fontWeight: "600",
  },
  deleteButton: {
    borderWidth: 1,
    borderColor: "#6f2e3a",
    borderRadius: 8,
    backgroundColor: "#3f1b25",
    paddingVertical: 8,
    paddingHorizontal: 10,
  },
  deleteButtonText: {
    color: "#ff9fb0",
    fontSize: 11,
    fontWeight: "700",
  },
});
