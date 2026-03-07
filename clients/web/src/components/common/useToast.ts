import { useState } from 'react';

import type { ToastProps, ToastType } from './Toast';

export interface ToastOptions {
  type: ToastType;
  message: string;
  description?: string;
  duration?: number;
}

export function useToast() {
  const [toasts, setToasts] = useState<Array<Omit<ToastProps, 'onClose'>>>([]);

  const addToast = ({
    type,
    message,
    description,
    duration = 5000,
  }: ToastOptions) => {
    const id = `toast-${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, message, description, duration }]);
    return id;
  };

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((toast) => toast.id !== id));
  };

  const success = (message: string, description?: string, duration?: number) => {
    return addToast({ type: 'success', message, description, duration });
  };

  const error = (message: string, description?: string, duration?: number) => {
    return addToast({ type: 'error', message, description, duration });
  };

  const warning = (message: string, description?: string, duration?: number) => {
    return addToast({ type: 'warning', message, description, duration });
  };

  const info = (message: string, description?: string, duration?: number) => {
    return addToast({ type: 'info', message, description, duration });
  };

  return {
    toasts,
    addToast,
    removeToast,
    success,
    error,
    warning,
    info,
  };
}
