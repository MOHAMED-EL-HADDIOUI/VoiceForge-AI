import { useEffect } from "react";

interface KeyboardShortcutMap {
  onNewConversation: () => void;
  onSearch: () => void;
  onToggleSidebar?: () => void;
  onSettings?: () => void;
}

export function useKeyboardShortcuts({ 
  onNewConversation, 
  onSearch,
  onToggleSidebar,
  onSettings,
}: KeyboardShortcutMap): void {
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      const isInput = target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement;
      const isEditing = target.isContentEditable;

      if (event.ctrlKey || event.metaKey) {
        switch (event.key.toLowerCase()) {
          case "k":
            event.preventDefault();
            onNewConversation();
            break;
          case "l":
            if (!isInput && !isEditing) {
              event.preventDefault();
              onToggleSidebar?.();
            }
            break;
          case ",":
            event.preventDefault();
            onSettings?.();
            break;
        }
        return;
      }

      if (!isInput && !isEditing) {
        switch (event.key) {
          case "/":
            event.preventDefault();
            onSearch();
            break;
          case "n":
            event.preventDefault();
            onNewConversation();
            break;
          case "Escape":
            onToggleSidebar?.();
            break;
        }
      }
    };

    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onNewConversation, onSearch, onToggleSidebar, onSettings]);
}
