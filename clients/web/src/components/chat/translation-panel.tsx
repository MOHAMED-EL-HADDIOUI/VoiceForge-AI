import { Languages, Loader2, ScanSearch, Wand2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useTranslation } from "@/hooks/useTranslation";

const DEFAULT_LANGUAGES: Record<string, string> = {
  en: "English",
  es: "Spanish",
  fr: "French",
  de: "German",
  it: "Italian",
  pt: "Portuguese",
  ja: "Japanese",
  ko: "Korean",
  zh: "Chinese",
  ar: "Arabic",
  hi: "Hindi",
};

interface TranslationPanelProps {
  initialText: string;
  disabled?: boolean;
  onApplyTranslatedText: (value: string) => void;
}

export function TranslationPanel({
  initialText,
  disabled = false,
  onApplyTranslatedText,
}: TranslationPanelProps): JSX.Element {
  const { languages, loading, translate, detectLanguage } = useTranslation();
  const [sourceText, setSourceText] = useState(initialText);
  const [sourceLang, setSourceLang] = useState("auto");
  const [targetLang, setTargetLang] = useState("en");
  const [detectedLang, setDetectedLang] = useState<string | null>(null);
  const [translatedText, setTranslatedText] = useState("");
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const languageOptions = useMemo(() => {
    const merged = {
      ...DEFAULT_LANGUAGES,
      ...languages,
    };
    return Object.entries(merged).sort((left, right) => left[1].localeCompare(right[1]));
  }, [languages]);

  useEffect(() => {
    if (!sourceText.trim() && initialText.trim()) {
      setSourceText(initialText);
    }
  }, [initialText, sourceText]);

  const runDetection = async (): Promise<string | null> => {
    const normalized = sourceText.trim();
    if (!normalized) {
      toast.error("Enter text to detect language");
      return null;
    }
    setIsProcessing(true);
    try {
      const detection = await detectLanguage({ text: normalized });
      if (!detection) {
        toast.error("Language detection failed");
        return null;
      }
      setDetectedLang(detection.language);
      setLatencyMs(detection.latency_ms);
      toast.success(`Detected ${detection.language.toUpperCase()}`);
      return detection.language;
    } finally {
      setIsProcessing(false);
    }
  };

  const runTranslate = async (): Promise<void> => {
    const normalized = sourceText.trim();
    if (!normalized) {
      toast.error("Enter text to translate");
      return;
    }
    if (!targetLang.trim()) {
      toast.error("Select a target language");
      return;
    }

    setIsProcessing(true);
    try {
      let resolvedSource = sourceLang;
      if (resolvedSource === "auto") {
        const detection = await detectLanguage({ text: normalized });
        if (!detection) {
          toast.error("Language detection failed");
          return;
        }
        resolvedSource = detection.language;
        setDetectedLang(detection.language);
      }

      const translation = await translate({
        text: normalized,
        source_lang: resolvedSource,
        target_lang: targetLang,
        preserve_formatting: true,
      });
      if (!translation) {
        toast.error("Translation failed");
        return;
      }

      setTranslatedText(translation.translated_text);
      setLatencyMs(translation.latency_ms);
      toast.success(
        `Translated ${translation.source_lang.toUpperCase()} -> ${translation.target_lang.toUpperCase()}`,
      );
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <section className="mx-auto w-full max-w-3xl rounded-xl border border-zinc-300 bg-white/90 p-4 dark:border-zinc-800 dark:bg-zinc-900/80">
      <div className="mb-3 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Languages className="h-4 w-4 text-brand" />
          <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Translation Panel</h2>
        </div>
        {loading ? <Loader2 className="h-4 w-4 animate-spin text-zinc-500" /> : null}
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
          Source
          <select
            className="mt-1 h-9 w-full rounded-md border border-zinc-300 bg-white px-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            value={sourceLang}
            onChange={(event) => setSourceLang(event.target.value)}
            disabled={disabled || isProcessing}
          >
            <option value="auto">Auto detect</option>
            {languageOptions.map(([code, name]) => (
              <option key={code} value={code}>
                {name} ({code.toUpperCase()})
              </option>
            ))}
          </select>
        </label>

        <label className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
          Target
          <select
            className="mt-1 h-9 w-full rounded-md border border-zinc-300 bg-white px-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            value={targetLang}
            onChange={(event) => setTargetLang(event.target.value)}
            disabled={disabled || isProcessing}
          >
            {languageOptions.map(([code, name]) => (
              <option key={code} value={code}>
                {name} ({code.toUpperCase()})
              </option>
            ))}
          </select>
        </label>

        <div className="flex items-end gap-2">
          <Button
            variant="secondary"
            size="sm"
            className="h-9 flex-1"
            disabled={disabled || isProcessing}
            onClick={() => {
              void runDetection();
            }}
          >
            <ScanSearch className="mr-1 h-4 w-4" />
            Detect
          </Button>
          <Button
            size="sm"
            className="h-9 flex-1"
            disabled={disabled || isProcessing}
            onClick={() => {
              void runTranslate();
            }}
          >
            <Wand2 className="mr-1 h-4 w-4" />
            Translate
          </Button>
        </div>
      </div>

      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <div>
          <p className="mb-1 text-xs font-medium text-zinc-600 dark:text-zinc-300">Source text</p>
          <Textarea
            value={sourceText}
            onChange={(event) => setSourceText(event.target.value)}
            className="min-h-[100px] text-sm"
            placeholder="Paste text to detect or translate..."
            disabled={disabled || isProcessing}
          />
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <p className="text-xs font-medium text-zinc-600 dark:text-zinc-300">Translated text</p>
            <Button
              variant="ghost"
              size="sm"
              disabled={!translatedText.trim() || disabled}
              onClick={() => onApplyTranslatedText(translatedText)}
            >
              Use In Composer
            </Button>
          </div>
          <Textarea
            value={translatedText}
            onChange={(event) => setTranslatedText(event.target.value)}
            className="min-h-[100px] text-sm"
            placeholder="Translation result will appear here..."
            disabled={disabled}
          />
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Input
          value={detectedLang ? `Detected: ${detectedLang.toUpperCase()}` : "Detected: n/a"}
          readOnly
          className="h-8 w-44 text-xs"
        />
        <Input
          value={latencyMs !== null ? `Latency: ${latencyMs}ms` : "Latency: n/a"}
          readOnly
          className="h-8 w-36 text-xs"
        />
      </div>
    </section>
  );
}
