import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

export type NotificationType = "info" | "success" | "warning" | "error" | "system";

export interface AppNotification {
    id: string;
    type: NotificationType;
    title: string;
    body: string;
    timestamp: string;
    read: boolean;
    action?: { label: string; href: string };
}

interface NotificationState {
    notifications: AppNotification[];
    addNotification: (notification: Omit<AppNotification, "id" | "timestamp" | "read">) => void;
    markAsRead: (id: string) => void;
    markAllAsRead: () => void;
    removeNotification: (id: string) => void;
    clearAll: () => void;
    unreadCount: () => number;
}

export const useNotificationStore = create<NotificationState>()(
    persist(
        (set, get) => ({
            notifications: [],

            addNotification: (notification) =>
                set((state) => ({
                    notifications: [
                        {
                            ...notification,
                            id: crypto.randomUUID(),
                            timestamp: new Date().toISOString(),
                            read: false,
                        },
                        ...state.notifications,
                    ].slice(0, 50), // Keep max 50 notifications
                })),

            markAsRead: (id) =>
                set((state) => ({
                    notifications: state.notifications.map((n) =>
                        n.id === id ? { ...n, read: true } : n
                    ),
                })),

            markAllAsRead: () =>
                set((state) => ({
                    notifications: state.notifications.map((n) => ({ ...n, read: true })),
                })),

            removeNotification: (id) =>
                set((state) => ({
                    notifications: state.notifications.filter((n) => n.id !== id),
                })),

            clearAll: () => set({ notifications: [] }),

            unreadCount: () => get().notifications.filter((n) => !n.read).length,
        }),
        {
            name: "voiceforge.notifications",
            storage: createJSONStorage(() => window.localStorage),
            partialize: (state) => ({ notifications: state.notifications }),
        }
    )
);
