import React, { useState, useRef, useEffect } from 'react';
import { useKeyboardNavigation } from '../../hooks/useAccessibility';

export interface DropdownItem {
  id: string;
  label: string;
  icon?: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
}

export interface DropdownProps {
  trigger: React.ReactElement;
  items: DropdownItem[];
  position?: 'left' | 'right';
  className?: string;
}

export const Dropdown: React.FC<DropdownProps> = ({
  trigger,
  items,
  position = 'right',
  className = '',
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [focusedIndex, setFocusedIndex] = useState(0);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement>(null);

  useKeyboardNavigation({
    onEscape: () => setIsOpen(false),
    onArrowDown: () => {
      if (isOpen) {
        setFocusedIndex((prev) => (prev + 1) % items.length);
      }
    },
    onArrowUp: () => {
      if (isOpen) {
        setFocusedIndex((prev) => (prev - 1 + items.length) % items.length);
      }
    },
    onEnter: () => {
      if (isOpen) {
        const item = items[focusedIndex];
        if (!item.disabled) {
          item.onClick();
          setIsOpen(false);
        }
      }
    },
  });

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        triggerRef.current &&
        !triggerRef.current.contains(event.target as Node)
      ) {
        setIsOpen(false);
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [isOpen]);

  const handleTriggerClick = () => {
    setIsOpen(!isOpen);
    setFocusedIndex(0);
  };

  const triggerWithProps = React.cloneElement(trigger, {
    ref: triggerRef,
    onClick: handleTriggerClick,
    'aria-expanded': isOpen,
    'aria-haspopup': 'true',
  });

  return (
    <div className={`relative inline-block ${className}`}>
      {triggerWithProps}

      {isOpen && (
        <div
          ref={dropdownRef}
          className={`
            absolute mt-2 w-56 bg-white rounded-lg shadow-lg border border-gray-200
            animate-scale-in z-50
            ${position === 'left' ? 'left-0' : 'right-0'}
          `}
          role="menu"
          aria-orientation="vertical"
        >
          <div className="py-1">
            {items.map((item, index) => (
              <button
                key={item.id}
                onClick={() => {
                  if (!item.disabled) {
                    item.onClick();
                    setIsOpen(false);
                  }
                }}
                disabled={item.disabled}
                className={`
                  w-full flex items-center gap-3 px-4 py-2 text-sm text-left
                  transition-colors
                  ${item.disabled ? 'opacity-50 cursor-not-allowed' : ''}
                  ${item.danger ? 'text-red-600 hover:bg-red-50' : 'text-gray-700 hover:bg-gray-100'}
                  ${focusedIndex === index ? 'bg-gray-100' : ''}
                `}
                role="menuitem"
                tabIndex={focusedIndex === index ? 0 : -1}
              >
                {item.icon && (
                  <span className="flex-shrink-0" aria-hidden="true">
                    {item.icon}
                  </span>
                )}
                <span>{item.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default Dropdown;
