import { useRef, useEffect } from "react";
import { Send, Zap } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { sanitizeText } from "@/lib/sanitize";
import { VoiceButton } from "@/components/chat/voice-button";

interface ComposerProps {
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
  onSubmit: (value: string, audioBlobKey?: string) => void;
}

export function Composer({ value, disabled, onChange, onSubmit }: ComposerProps): JSX.Element {
  const formRef = useRef<HTMLFormElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 200)}px`;
    }
  }, [value]);

  const triggerSubmit = () => {
    const safe = sanitizeText(value);
    if (!safe) return;
    onSubmit(safe);
  };

  return (
    <div className="relative mx-auto w-full max-w-4xl px-2 pb-4 md:px-6 md:pb-8">
      <form
        ref={formRef}
        className={[
          "group relative flex flex-col gap-2 rounded-[28px] border border-zinc-200 bg-white/70 p-3 shadow-2xl backdrop-blur-2xl transition-all duration-500 hover:border-brand/30 dark:border-zinc-800 dark:bg-zinc-900/70",
          disabled ? "opacity-60 grayscale-[0.5]" : "hover:shadow-brand/5 dark:hover:shadow-brand/10"
        ].join(" ")}
        onSubmit={(event) => {
          event.preventDefault();
          triggerSubmit();
        }}
      >
        <div className="flex flex-col gap-3 md:gap-4">
          <Textarea
            ref={textareaRef}
            value={value}
            onChange={(event) => onChange(event.target.value)}
            placeholder="Type your neural query..."
            aria-label="Message input"
            className="min-h-[48px] max-h-[72px] md:min-h-[60px] md:max-h-[200px] w-full resize-none border-0 bg-transparent p-0 text-base font-medium placeholder:text-zinc-400 focus-visible:ring-0 dark:placeholder:text-zinc-600"
            disabled={disabled}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                triggerSubmit();
              }
            }}
          />

          <div className="flex items-center justify-between border-t border-zinc-100 pt-3 dark:border-zinc-800">
            <div className="flex items-center gap-1">
              <VoiceButton
                disabled={disabled}
                onVoiceSubmit={({ transcript, blobKey }) => {
                  const safe = sanitizeText(transcript);
                  if (!safe) return;
                  onSubmit(safe, blobKey);
                }}
              />
              <Button variant="ghost" size="icon" className="h-10 w-10 border-0 rounded-xl text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800" type="button">
                <Zap className="h-5 w-5" />
              </Button>
            </div>

            <Button
              type="submit"
              disabled={disabled || !value.trim()}
              size="icon"
              className={[
                "h-10 w-10 rounded-2xl shadow-lg transition-all",
                !value.trim() ? "bg-zinc-100 text-zinc-400 dark:bg-zinc-800" : "bg-brand text-white shadow-brand/20 hover:scale-105 active:scale-95"
              ].join(" ")}
              aria-label="Send message"
            >
              <Send className="h-5 w-5" />
            </Button>
          </div>
        </div>
      </form>

      <p className="mt-3 text-center text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400 opacity-60">
        Neural Fabric V0.1 • Authorized Session
      </p>
    </div>
  );
}

