/**
 * Custom React Hooks
 * Reusable hooks for the VoiceForge platform
 */

// Accessibility hooks
export {
  useKeyboardNavigation,
  useFocusTrap,
  useAnnouncement,
  useAutoFocus,
  useSkipLinks,
  useLiveRegion,
  useKeyboardShortcuts as useAccessibilityKeyboardShortcuts,
  useAccessibleModal,
  useAccessibleForm,
  useReducedMotion,
  useHighContrast,
  useAriaExpanded,
} from './useAccessibility';

// Keyboard shortcuts
export {
  useKeyboardShortcuts,
  useShortcutsHelp,
  commonShortcuts,
  formatShortcut,
} from './useKeyboardShortcuts';
export type { KeyboardShortcut, UseKeyboardShortcutsOptions } from './useKeyboardShortcuts';

// Feature hooks
export { useTemplates } from './useTemplates';
export { useVoiceEffects } from './useVoiceEffects';
export { useVoiceCloning } from './useVoiceCloning';
export { useCollaboration } from './useCollaboration';
export { useTranslation } from './useTranslation';
