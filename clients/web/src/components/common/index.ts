/**
 * Common UI Components
 * Reusable components for the VoiceForge platform
 */

// Layout & Structure
export { Card, CardHeader, CardFooter } from './Card';
export type { CardProps, CardHeaderProps, CardFooterProps } from './Card';

export { Modal, ConfirmModal } from './Modal';
export type { ModalProps, ConfirmModalProps } from './Modal';

// Feedback & Status
export { ErrorBoundary } from './ErrorBoundary';
export { withErrorBoundary } from './ErrorBoundary';

export { 
  Spinner, 
  PageLoading,
  InlineLoading,
  ButtonLoading,
  SkeletonText, 
  SkeletonCard,
  SkeletonList,
  LoadingOverlay, 
  PulseIndicator,
  ShimmerEffect,
} from './LoadingStates';

export { 
  EmptyState,
  NoTemplatesEmptyState,
  NoVoicesEmptyState,
  NoConversationsEmptyState,
  SearchEmptyState,
  ErrorEmptyState,
  OfflineEmptyState
} from './EmptyState';
export type { EmptyStateProps } from './EmptyState';

export { Toast, ToastContainer } from './Toast';
export type { ToastProps, ToastType } from './Toast';
export { useToast } from './useToast';
export type { ToastOptions } from './useToast';

export { ProgressBar, CircularProgress, StepProgress } from './ProgressBar';
export type { ProgressBarProps, CircularProgressProps, StepProgressProps } from './ProgressBar';

export { Badge, StatusBadge } from './Badge';
export type { BadgeProps, StatusBadgeProps } from './Badge';

// Navigation & Interaction
export { Tabs } from './Tabs';
export type { TabsProps, Tab } from './Tabs';

export { Dropdown } from './Dropdown';
export type { DropdownProps, DropdownItem } from './Dropdown';

export { Tooltip } from './Tooltip';
export type { TooltipProps } from './Tooltip';
