import {
  Check,
  Copy,
  Pencil,
  RotateCcw,
  Trash2,
  Volume2,
  VolumeX,
  Cpu,
  User,
  ShieldCheck
} from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { MessageContent } from "@/components/chat/message-content";
import { sanitizeText } from "@/lib/sanitize";
import { useTextToSpeech } from "@/services/audio/tts";
import type { Message } from "@/types/chat";

interface MessageBubbleProps {
  message: Message;
  onEditMessage: (messageId: string, content: string) => void;
  onRegenerateMessage: (messageId: string) => void;
  onDeleteMessage?: (messageId: string) => void;
}

export function MessageBubble({ message, onEditMessage, onRegenerateMessage, onDeleteMessage }: MessageBubbleProps): JSX.Element {
  const [isEditing, setIsEditing] = useState(false);
  const [draft, setDraft] = useState(message.content);
  const [copied, setCopied] = useState(false);
  const tts = useTextToSpeech();

  const isUser = message.role === "user";

  return (
    <article
      className={[
        "group mx-auto flex w-full max-w-4xl flex-col gap-2 px-2 py-4 md:gap-3 md:px-4 md:py-8 transition-all",
        isUser ? "items-end" : "items-start",
      ].join(" ")}
      aria-label={`${message.role} message`}
    >
      <div className={[
        "flex gap-2 max-w-[85%] break-words md:max-w-[80%] md:gap-4",
        isUser ? "flex-row-reverse" : "flex-row"
      ].join(" ")}>

        {/* Identity Token */}
        <div className={[
          "hidden sm:flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl shadow-lg transition-transform group-hover:scale-105",
          isUser
            ? "bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900"
            : "bg-brand text-white shadow-brand/20 ring-4 ring-brand/5"
        ].join(" ")}>
          {isUser ? <User className="h-5 w-5" /> : <Cpu className="h-5 w-5" />}
        </div>

        <div className="flex flex-col gap-2">
          {/* Header Info */}
          <div className={[
            "flex items-center gap-3 px-1",
            isUser ? "justify-end" : "justify-start"
          ].join(" ")}>
            <span className="text-[10px] font-black uppercase tracking-widest text-zinc-500">
              {isUser ? "Authorized User" : message.modelId || "Neural Assistant"}
            </span>
            {!isUser && (
              <div className="flex items-center gap-1 rounded-full bg-emerald-500/10 px-1.5 py-0.5 text-[8px] font-black uppercase tracking-tighter text-emerald-600 ring-1 ring-emerald-500/20">
                <ShieldCheck className="h-2.5 w-2.5" /> Verified
              </div>
            )}
          </div>

          {/* Message Body */}
          <div
            className={[
              "relative rounded-3xl p-4 md:p-5 shadow-sm transition-all duration-300",
              isUser
                ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900 rounded-tr-none"
                : "border border-zinc-200 bg-white text-zinc-900 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100 rounded-tl-none hover:shadow-xl hover:shadow-zinc-200/40 dark:hover:shadow-brand/5"
            ].join(" ")}
          >
            {isEditing ? (
              <div className="flex flex-col gap-3 min-w-[300px]">
                <Input
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  className="bg-transparent border-zinc-500/30 focus:border-brand h-10 text-sm focus-visible:ring-offset-0 focus-visible:ring-1"
                  aria-label="Edit message"
                />
                <div className="flex justify-end gap-2">
                  <Button variant="ghost" size="sm" className="h-8 text-xs font-bold uppercase tracking-widest" onClick={() => setIsEditing(false)}>
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    className="h-8 px-4 text-xs font-black uppercase tracking-widest bg-brand hover:brightness-110"
                    onClick={() => {
                      const safe = sanitizeText(draft);
                      if (!safe) {
                        toast.error("Message cannot be empty");
                        return;
                      }
                      onEditMessage(message.id, safe);
                      setIsEditing(false);
                    }}
                  >
                    Save
                  </Button>
                </div>
              </div>
            ) : (
              <div className="prose prose-sm dark:prose-invert max-w-none">
                <MessageContent content={message.content} />
              </div>
            )}

            {message.streaming && (
              <div className="mt-4 flex items-center gap-2">
                <div className="h-1.5 w-1.5 rounded-full bg-brand animate-ping" />
                <span className="text-[10px] font-black uppercase tracking-[0.2em] text-brand italic">Neural Stream Active</span>
              </div>
            )}
          </div>

          {/* Response Meta / Actions */}
          {!isEditing && (
            <div className={[
              "flex items-center gap-1 py-1 transition-all duration-200 md:opacity-0 group-hover:opacity-100",
              isUser ? "justify-end" : "justify-start"
            ].join(" ")}>
              <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-400"
                aria-label="Copy message"
                onClick={async () => {
                  if (!message.content) return;
                  await navigator.clipboard.writeText(message.content);
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1200);
                  toast.success("Identity segment copied");
                }}
              >
                {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              </Button>

              {!isUser && (
                <>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 rounded-lg hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-400"
                    aria-label="Regenerate response"
                    onClick={() => onRegenerateMessage(message.id)}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className={[
                      "h-8 w-8 rounded-lg transition-colors",
                      tts.isPlaying ? "bg-brand/10 text-brand" : "hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-400"
                    ].join(" ")}
                    aria-label={tts.isPlaying ? "Pause speech" : "Play speech"}
                    onClick={() => {
                      if (tts.isPlaying) {
                        tts.pause();
                        return;
                      }
                      tts.play(message.content);
                    }}
                  >
                    {tts.isPlaying ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
                  </Button>
                </>
              )}

              {isUser && (
                <>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 rounded-lg text-zinc-400"
                    onClick={() => setIsEditing(true)}
                    aria-label="Edit message"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  {onDeleteMessage && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 rounded-lg text-rose-500 hover:bg-rose-500/10"
                      aria-label="Delete message"
                      onClick={() => {
                        if (window.confirm("Delete this message?")) {
                          onDeleteMessage(message.id);
                        }
                      }}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
