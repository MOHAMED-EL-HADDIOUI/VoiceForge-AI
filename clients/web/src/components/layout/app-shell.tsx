import { type ReactNode, useMemo, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { Header } from "@/components/layout/header";
import { Sidebar } from "@/components/layout/sidebar";
import { getErrorStatus } from "@/lib/api-error";
import { deleteConversation as deleteConversationRequest } from "@/services/api/conversations";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { useKeyboardShortcuts } from "@/hooks/use-keyboard-shortcuts";
import { useChatStore } from "@/store/chat-store";
import { usePreferencesStore } from "@/store/preferences-store";
import type { Conversation } from "@/types/chat";

interface AppShellProps {
  title: string;
  onLogout: () => Promise<void>;
  children: ReactNode;
}

export function AppShell({ title, onLogout, children }: AppShellProps): JSX.Element {
  const navigate = useNavigate();
  const conversationsById = useChatStore((state) => state.conversations);
  const orderedConversationIds = useChatStore((state) => state.orderedConversationIds);
  const activeConversationId = useChatStore((state) => state.activeConversationId);
  const setActiveConversation = useChatStore((state) => state.setActiveConversation);
  const setSearch = useChatStore((state) => state.setSearch);
  const search = useChatStore((state) => state.search);
  const createConversation = useChatStore((state) => state.createConversation);
  const deleteConversation = useChatStore((state) => state.deleteConversation);
  const sidebarCollapsed = usePreferencesStore((state) => state.sidebarCollapsed);

  const conversations = useMemo<Conversation[]>(
    () => orderedConversationIds.map((id) => conversationsById[id]).filter(Boolean),
    [conversationsById, orderedConversationIds],
  );

  const [isConfirmOpen, setIsConfirmOpen] = useState(false);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isDeletingConversation, setIsDeletingConversation] = useState(false);

  const openConversation = (conversationId: string): void => {
    setActiveConversation(conversationId);
    navigate(`/chat/${conversationId}`);
  };

  const createAndOpenConversation = (): string => {
    const conversationId = createConversation();
    navigate(`/chat/${conversationId}`);
    return conversationId;
  };

  useKeyboardShortcuts({
    onNewConversation: () => {
      createAndOpenConversation();
    },
    onSearch: () => {
      window.dispatchEvent(new CustomEvent("voiceforge-focus-search"));
    },
  });

  return (
    <div className="flex h-screen w-screen bg-zinc-100 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
      <div className="hidden md:block">
        <Sidebar
          collapsed={sidebarCollapsed}
          search={search}
          onSearchChange={setSearch}
          conversations={conversations}
          activeConversationId={activeConversationId}
          onSelectConversation={openConversation}
          onCreateConversation={createAndOpenConversation}
          onDeleteConversation={(conversationId) => {
            setPendingDeleteId(conversationId);
            setIsConfirmOpen(true);
          }}
        />
      </div>

      <div className="flex flex-1 flex-col">
        <Header
          title={title}
          onLogout={onLogout}
          onOpenMobileSidebar={() => {
            setIsMobileSidebarOpen(true);
          }}
        />
        <main className="flex-1 overflow-hidden">{children}</main>
      </div>

      <Dialog open={isMobileSidebarOpen} onOpenChange={setIsMobileSidebarOpen}>
        <DialogContent className="bottom-0 left-0 right-0 top-auto h-[80vh] w-auto max-w-none translate-x-0 translate-y-0 rounded-b-none rounded-t-2xl p-0 md:hidden">
          <DialogTitle className="px-4 pt-4 text-base font-semibold">Conversations</DialogTitle>
          <DialogDescription className="px-4 text-sm text-zinc-600 dark:text-zinc-400">
            Resume, search, and manage your chat history.
          </DialogDescription>
          <div className="h-full">
            <Sidebar
              collapsed={false}
              search={search}
              onSearchChange={setSearch}
              conversations={conversations}
              activeConversationId={activeConversationId}
              onSelectConversation={(conversationId) => {
                openConversation(conversationId);
                setIsMobileSidebarOpen(false);
              }}
              onCreateConversation={() => {
                createAndOpenConversation();
                setIsMobileSidebarOpen(false);
              }}
              onDeleteConversation={(conversationId) => {
                setPendingDeleteId(conversationId);
                setIsConfirmOpen(true);
                setIsMobileSidebarOpen(false);
              }}
            />
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={isConfirmOpen} onOpenChange={setIsConfirmOpen}>
        <DialogContent>
          <DialogTitle className="text-lg font-semibold">Delete conversation?</DialogTitle>
          <DialogDescription className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            This action cannot be undone.
          </DialogDescription>
          <div className="mt-6 flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setIsConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={isDeletingConversation}
              onClick={async () => {
                if (!pendingDeleteId) {
                  setIsConfirmOpen(false);
                  return;
                }

                setIsDeletingConversation(true);

                try {
                  await deleteConversationRequest(pendingDeleteId);
                } catch (error) {
                  const status = getErrorStatus(error);
                  if (status !== 404) {
                    toast.error("Unable to delete conversation. Please retry.");
                    setIsDeletingConversation(false);
                    return;
                  }
                }

                const nextConversationId = orderedConversationIds.find((id) => id !== pendingDeleteId) ?? null;
                deleteConversation(pendingDeleteId);
                if (nextConversationId) {
                  navigate(`/chat/${nextConversationId}`);
                } else {
                  navigate("/chat");
                }

                toast.success("Conversation deleted");
                setPendingDeleteId(null);
                setIsConfirmOpen(false);
                setIsDeletingConversation(false);
              }}
            >
              {isDeletingConversation ? "Deleting..." : "Delete"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
