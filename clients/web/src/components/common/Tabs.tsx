import React, { useState } from 'react';
import { useKeyboardNavigation } from '../../hooks/useAccessibility';

export interface Tab {
  id: string;
  label: string;
  icon?: React.ReactNode;
  content: React.ReactNode;
  disabled?: boolean;
  badge?: number;
}

export interface TabsProps {
  tabs: Tab[];
  defaultTab?: string;
  onChange?: (tabId: string) => void;
  variant?: 'line' | 'pills';
  className?: string;
}

export const Tabs: React.FC<TabsProps> = ({
  tabs,
  defaultTab,
  onChange,
  variant = 'line',
  className = '',
}) => {
  const [activeTab, setActiveTab] = useState(defaultTab || tabs[0]?.id);
  const [focusedIndex, setFocusedIndex] = useState(0);

  useKeyboardNavigation({
    onArrowLeft: () => {
      const newIndex = (focusedIndex - 1 + tabs.length) % tabs.length;
      setFocusedIndex(newIndex);
      if (!tabs[newIndex].disabled) {
        handleTabChange(tabs[newIndex].id);
      }
    },
    onArrowRight: () => {
      const newIndex = (focusedIndex + 1) % tabs.length;
      setFocusedIndex(newIndex);
      if (!tabs[newIndex].disabled) {
        handleTabChange(tabs[newIndex].id);
      }
    },
  });

  const handleTabChange = (tabId: string) => {
    setActiveTab(tabId);
    onChange?.(tabId);
  };

  return (
    <div className={className}>
      {/* Tab list */}
      <div
        role="tablist"
        aria-label="Tabs"
        className={`
          flex gap-1
          ${variant === 'line' ? 'border-b border-gray-200' : ''}
        `}
      >
        {tabs.map((tab, index) => {
          const isActive = tab.id === activeTab;
          const isFocused = index === focusedIndex;

          return (
            <button
              key={tab.id}
              role="tab"
              aria-selected={isActive}
              aria-controls={`tabpanel-${tab.id}`}
              id={`tab-${tab.id}`}
              tabIndex={isFocused ? 0 : -1}
              disabled={tab.disabled}
              onClick={() => {
                setFocusedIndex(index);
                handleTabChange(tab.id);
              }}
              className={`
                flex items-center gap-2 px-4 py-2 text-sm font-medium
                transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2
                ${tab.disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
                ${
                  variant === 'line'
                    ? `
                      border-b-2 -mb-px
                      ${isActive ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-gray-600 hover:text-gray-900 hover:border-gray-300'}
                    `
                    : `
                      rounded-lg
                      ${isActive ? 'bg-indigo-100 text-indigo-700' : 'text-gray-600 hover:bg-gray-100'}
                    `
                }
              `}
            >
              {tab.icon && (
                <span className="flex-shrink-0" aria-hidden="true">
                  {tab.icon}
                </span>
              )}
              <span>{tab.label}</span>
              {tab.badge !== undefined && tab.badge > 0 && (
                <span
                  className={`
                    ml-2 px-2 py-0.5 text-xs font-medium rounded-full
                    ${isActive ? 'bg-indigo-600 text-white' : 'bg-gray-200 text-gray-700'}
                  `}
                  aria-label={`${tab.badge} items`}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tab panels */}
      <div className="mt-4">
        {tabs.map((tab) => (
          <div
            key={tab.id}
            role="tabpanel"
            id={`tabpanel-${tab.id}`}
            aria-labelledby={`tab-${tab.id}`}
            hidden={tab.id !== activeTab}
            tabIndex={0}
          >
            {tab.id === activeTab && tab.content}
          </div>
        ))}
      </div>
    </div>
  );
};

export default Tabs;
