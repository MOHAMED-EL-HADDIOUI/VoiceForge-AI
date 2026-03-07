import { memo, useEffect, useMemo, useRef, useState } from "react";
import { Search, Plus, MessageSquare, History, Trash2, Clock, ChevronRight } from "lucide-react";
import { FixedSizeList, type ListChildComponentProps } from "react-window";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import type { Conversation } from "@/types/chat";

interface SidebarProps {
  collapsed: boolean;
  search: string;
  onSearchChange: (value: string) => void;
  conversations: Conversation[];
  activeConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  onCreateConversation: () => void;
  onDeleteConversation: (conversationId: string) => void;
}

interface SidebarRowData {
  conversations: Conversation[];
  activeConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  onDeleteConversation: (conversationId: string) => void;
}

const ConversationRow = memo(({ index, style, data }: ListChildComponentProps<SidebarRowData>) => {
  const conversation = data.conversations[index];
  const isActive = data.activeConversationId === conversation.id;

  return (
    <div style={style} className="px-3 py-1">
      <div
        className={[
          "group relative flex items-center justify-between gap-3 rounded-xl border p-3 transition-all duration-200 cursor-pointer overflow-hidden",
          isActive
            ? "border-brand/40 bg-brand/5 shadow-sm shadow-brand/10 ring-1 ring-brand/20"
            : "border-transparent bg-transparent hover:bg-zinc-200/50 dark:hover:bg-zinc-800/50",
        ].join(" ")}
        onClick={() => data.onSelectConversation(conversation.id)}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            data.onSelectConversation(conversation.id);
          }
        }}
        role="button"
        tabIndex={0}
        aria-label={`Open conversation ${conversation.title || "New Thread"}`}
      >
        <div className="flex flex-1 items-center gap-3 overflow-hidden">
          <div className={[
            "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition-colors",
            isActive ? "bg-brand text-white" : "bg-zinc-200 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400"
          ].join(" ")}>
            <MessageSquare className="h-4 w-4" />
          </div>
          <div className="flex-1 overflow-hidden">
            <p className={[
              "truncate text-sm font-semibold transition-colors",
              isActive ? "text-zinc-900 dark:text-zinc-50" : "text-zinc-700 dark:text-zinc-300"
            ].join(" ")}>
              {conversation.title || "New Thread"}
            </p>
            <p className="truncate text-[10px] font-medium uppercase tracking-widest text-zinc-400">
              {new Date(conversation.updatedAt).toLocaleDateString([], { month: 'short', day: 'numeric' })}
            </p>
          </div>
        </div>

        <button
          type="button"
          className={[
            "flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 hover:bg-red-500/10 hover:text-red-500 md:opacity-0 transition-opacity",
            isActive ? "md:opacity-100" : "group-hover:md:opacity-100"
          ].join(" ")}
          onClick={(e) => {
            e.stopPropagation();
            data.onDeleteConversation(conversation.id);
          }}
          aria-label={`Delete ${conversation.title}`}
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
});
ConversationRow.displayName = "ConversationRow";

export function Sidebar({
  collapsed,
  search,
  onSearchChange,
  conversations,
  activeConversationId,
  onSelectConversation,
  onCreateConversation,
  onDeleteConversation,
}: SidebarProps): JSX.Element {
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const [viewportHeight, setViewportHeight] = useState(() => Math.max(280, window.innerHeight - 240));
  const debouncedSearch = useDebouncedValue(search, 200);

  const filteredConversations = useMemo(() => {
    if (!debouncedSearch.trim()) return conversations;
    const normalized = debouncedSearch.toLowerCase();
    return conversations.filter((conversation) =>
      (conversation.title || "").toLowerCase().includes(normalized)
    );
  }, [conversations, debouncedSearch]);

  const rowData = useMemo<SidebarRowData>(
    () => ({
      conversations: filteredConversations,
      activeConversationId,
      onSelectConversation,
      onDeleteConversation,
    }),
    [activeConversationId, filteredConversations, onDeleteConversation, onSelectConversation],
  );

  useEffect(() => {
    const handler = () => {
      setViewportHeight(Math.max(280, window.innerHeight - 240));
    };
    window.addEventListener("resize", handler);
    return () => window.removeEventListener("resize", handler);
  }, []);

  useEffect(() => {
    const handler = () => {
      searchInputRef.current?.focus();
    };
    window.addEventListener("voiceforge-focus-search", handler);
    return () => window.removeEventListener("voiceforge-focus-search", handler);
  }, []);

  return (
    <aside
      className={[
        "relative flex flex-col h-full border-r border-zinc-200 bg-white/50 backdrop-blur-xl transition-all duration-300 dark:border-zinc-800 dark:bg-zinc-950/50",
        collapsed ? "w-0 overflow-hidden md:w-0 border-r-0" : "w-full md:w-[340px]",
      ].join(" ")}
      aria-label="Neural Threads"
    >
      <div className="flex h-full flex-col overflow-hidden">
        {/* New Chat Section */}
        <div className="p-4 space-y-4">
          <Button
            onClick={onCreateConversation}
            className="w-full h-12 rounded-2xl bg-zinc-900 text-white shadow-lg shadow-zinc-200/50 hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:shadow-none dark:hover:bg-zinc-200 transition-all font-black uppercase tracking-widest text-[10px]"
          >
            <Plus className="mr-2 h-4 w-4" />
            Initialize Sequence
          </Button>

          <div className="relative group/search">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-zinc-400 transition-colors group-focus-within/search:text-brand" />
            <Input
              ref={searchInputRef}
              value={search}
              onChange={(event) => onSearchChange(event.target.value)}
              placeholder="Search neural mesh..."
              className="h-11 pl-10 pr-4 rounded-xl border-zinc-200 bg-white/50 dark:border-zinc-800 dark:bg-zinc-900/50 focus:ring-brand"
            />
          </div>
        </div>

        {/* Chronology List Header */}
        <div className="px-6 py-2 flex items-center justify-between">
          <span className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400">Neural Threads</span>
          <History className="h-3 w-3 text-zinc-300" />
        </div>

        <div className="flex-1 overflow-hidden mt-1">
          {filteredConversations.length > 0 ? (
            <FixedSizeList
              itemCount={filteredConversations.length}
              itemSize={76}
              itemData={rowData}
              width="100%"
              height={viewportHeight}
              className="scrollbar-hide"
            >
              {ConversationRow}
            </FixedSizeList>
          ) : (
            <div className="flex flex-col items-center justify-center h-48 opacity-40">
              <div className="h-12 w-12 rounded-2xl bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center mb-3">
                <Clock className="h-6 w-6" />
              </div>
              <p className="text-xs font-bold uppercase tracking-widest">No nodes found</p>
            </div>
          )}
        </div>

        {/* Bottom Profile Insight (Visual only) */}
        {!collapsed && (
          <div className="p-4 border-t border-zinc-200 dark:border-zinc-800">
            <div className="flex items-center gap-3 rounded-2xl p-2 hover:bg-zinc-100 dark:hover:bg-zinc-800/50 transition-colors cursor-pointer group">
              <div className="h-10 w-10 rounded-xl bg-emerald-500/10 text-emerald-600 flex items-center justify-center ring-1 ring-emerald-500/20">
                <ChevronRight className="h-5 w-5" />
              </div>
              <div className="flex-1">
                <p className="text-xs font-black uppercase tracking-tight italic">System Status</p>
                <p className="text-[10px] text-zinc-500 font-bold">Node 0xAF... Connected</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
