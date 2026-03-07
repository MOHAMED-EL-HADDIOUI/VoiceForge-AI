import React from 'react';
import { useKeyboardShortcuts, commonShortcuts } from '../../hooks/useKeyboardShortcuts';

export interface AppShellProps {
  children: React.ReactNode;
  header?: React.ReactNode;
  sidebar?: React.ReactNode;
  footer?: React.ReactNode;
  onSearch?: () => void;
  onNewItem?: () => void;
}

/**
 * Main application shell with layout and keyboard shortcuts
 */
export const AppShell: React.FC<AppShellProps> = ({
  children,
  header,
  sidebar,
  footer,
  onSearch,
  onNewItem,
}) => {
  // Global keyboard shortcuts
  useKeyboardShortcuts({
    shortcuts: [
      {
        ...commonShortcuts.search,
        action: () => onSearch?.(),
      },
      {
        ...commonShortcuts.newItem,
        action: () => onNewItem?.(),
      },
    ].filter((s) => s.action),
  });

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Skip link for accessibility */}
      <a
        href="#main-content"
        className="skip-link"
      >
        Skip to main content
      </a>

      {/* Header */}
      {header && (
        <header className="sticky top-0 z-40 bg-white border-b border-gray-200">
          {header}
        </header>
      )}

      <div className="flex">
        {/* Sidebar */}
        {sidebar && (
          <aside className="hidden lg:block w-64 bg-white border-r border-gray-200 min-h-screen">
            <nav className="p-4">
              {sidebar}
            </nav>
          </aside>
        )}

        {/* Main content */}
        <main
          id="main-content"
          className="flex-1 p-6"
          tabIndex={-1}
        >
          {children}
        </main>
      </div>

      {/* Footer */}
      {footer && (
        <footer className="bg-white border-t border-gray-200 mt-auto">
          {footer}
        </footer>
      )}
    </div>
  );
};

export default AppShell;
