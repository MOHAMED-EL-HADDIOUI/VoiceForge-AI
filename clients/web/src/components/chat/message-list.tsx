import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { VariableSizeList, type ListChildComponentProps } from "react-window";

import { MessageBubble } from "@/components/chat/message-bubble";
import { Skeleton } from "@/components/ui/skeleton";
import type { Message } from "@/types/chat";

interface MessageListProps {
  messages: Message[];
  isLoading?: boolean;
  onEditMessage: (messageId: string, content: string) => void;
  onRegenerateMessage: (messageId: string) => void;
  onDeleteMessage?: (messageId: string) => void;
}

interface MessageRowData {
  messages: Message[];
  isLoading?: boolean;
  onEditMessage: (messageId: string, content: string) => void;
  onRegenerateMessage: (messageId: string) => void;
  onDeleteMessage?: (messageId: string) => void;
  onMeasure: (index: number, size: number) => void;
}

function estimateMessageRowHeight(message: Message): number {
  const contentLength = message.content.trim().length;
  const estimatedLines = Math.max(1, Math.ceil(contentLength / 70));
  const baseHeight = 110;
  const lineHeight = 22;
  const typingHeight = message.streaming ? 28 : 0;
  return baseHeight + estimatedLines * lineHeight + typingHeight;
}

function MessageRow({ index, style, data }: ListChildComponentProps<MessageRowData>): JSX.Element {
  const message = data.messages[index];
  const rowRef = useRef<HTMLDivElement | null>(null);

  useLayoutEffect(() => {
    const node = rowRef.current;
    if (!node) return;
    const nextSize = Math.ceil(node.getBoundingClientRect().height);
    data.onMeasure(index, nextSize);
  }, [data, index, message?.content, message?.streaming, message?.id]);

  if (data.isLoading) {
    return (
      <div style={style}>
        <div ref={rowRef} className="flex gap-3 p-4">
          <Skeleton className="h-8 w-8 rounded-full" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-20" />
            <Skeleton className="h-16 w-full rounded-xl" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={style}>
      <div ref={rowRef}>
        <MessageBubble
          message={message}
          onEditMessage={data.onEditMessage}
          onRegenerateMessage={data.onRegenerateMessage}
          onDeleteMessage={data.onDeleteMessage}
        />
      </div>
    </div>
  );
}

export function MessageList({ messages, isLoading = false, onEditMessage, onRegenerateMessage, onDeleteMessage }: MessageListProps): JSX.Element {
  const listRef = useRef<VariableSizeList | null>(null);
  const rowSizeMapRef = useRef<Record<number, number>>({});
  const [viewportHeight, setViewportHeight] = useState(() => Math.max(320, window.innerHeight - 330));

  const messageIds = useMemo(() => messages.map((message) => message.id).join("|"), [messages]);

  const handleMeasure = useCallback((index: number, size: number) => {
    const normalized = Math.max(90, size);
    if (rowSizeMapRef.current[index] === normalized) return;
    rowSizeMapRef.current[index] = normalized;
    listRef.current?.resetAfterIndex(index);
  }, []);

  const itemData = useMemo<MessageRowData>(
    () => ({
      messages,
      isLoading,
      onEditMessage,
      onRegenerateMessage,
      onDeleteMessage,
      onMeasure: handleMeasure,
    }),
    [messages, isLoading, onEditMessage, onRegenerateMessage, onDeleteMessage, handleMeasure],
  );

  const getItemSize = useCallback(
    (index: number): number => {
      if (isLoading) return 100;
      const message = messages[index];
      if (!message) return 120;
      return rowSizeMapRef.current[index] ?? estimateMessageRowHeight(message);
    },
    [messages, isLoading],
  );

  useEffect(() => {
    const handler = () => {
      setViewportHeight(Math.max(320, window.innerHeight - 330));
    };
    window.addEventListener("resize", handler);
    return () => window.removeEventListener("resize", handler);
  }, []);

  useEffect(() => {
    rowSizeMapRef.current = {};
    listRef.current?.resetAfterIndex(0, true);
  }, [messageIds]);

  useEffect(() => {
    if (messages.length === 0) return;
    listRef.current?.scrollToItem(messages.length - 1, "end");
  }, [messages.length]);

  return (
    <section className="flex-1 overflow-hidden" aria-live="polite" aria-label="Conversation messages">
      <VariableSizeList
        ref={listRef}
        itemCount={isLoading ? 5 : messages.length}
        itemSize={getItemSize}
        itemData={itemData}
        width="100%"
        height={viewportHeight}
      >
        {MessageRow}
      </VariableSizeList>
    </section>
  );
}
