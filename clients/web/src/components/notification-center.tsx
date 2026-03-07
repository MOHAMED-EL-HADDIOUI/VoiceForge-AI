import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
    Bell,
    X,
    Check,
    CheckCheck,
    Trash2,
    Info,
    AlertTriangle,
    AlertCircle,
    CheckCircle,
    Cpu,
    ArrowRight,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
    useNotificationStore,
    type AppNotification,
    type NotificationType,
} from "@/store/notification-store";

const typeConfig: Record<
    NotificationType,
    { icon: React.ComponentType<{ className?: string }>; color: string; bg: string }
> = {
    info: { icon: Info, color: "text-blue-500", bg: "bg-blue-500/10" },
    success: { icon: CheckCircle, color: "text-emerald-500", bg: "bg-emerald-500/10" },
    warning: { icon: AlertTriangle, color: "text-amber-500", bg: "bg-amber-500/10" },
    error: { icon: AlertCircle, color: "text-red-500", bg: "bg-red-500/10" },
    system: { icon: Cpu, color: "text-brand", bg: "bg-brand/10" },
};

function timeAgo(dateStr: string): string {
    const diff = Date.now() - new Date(dateStr).getTime();
    const seconds = Math.floor(diff / 1000);
    if (seconds < 60) return "Just now";
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    return `${days}d ago`;
}

export function NotificationCenter(): JSX.Element {
    const navigate = useNavigate();
    const [isOpen, setIsOpen] = useState(false);
    const panelRef = useRef<HTMLDivElement>(null);

    const notifications = useNotificationStore((s) => s.notifications);
    const markAsRead = useNotificationStore((s) => s.markAsRead);
    const markAllAsRead = useNotificationStore((s) => s.markAllAsRead);
    const removeNotification = useNotificationStore((s) => s.removeNotification);
    const clearAll = useNotificationStore((s) => s.clearAll);
    const addNotification = useNotificationStore((s) => s.addNotification);

    const unreadCount = notifications.filter((n) => !n.read).length;

    // Seed demo notifications on first visit
    useEffect(() => {
        if (notifications.length === 0) {
            addNotification({
                type: "system",
                title: "Welcome to VoiceForge AI",
                body: "Your neural workspace is configured and ready. Explore the dashboard to get started.",
                action: { label: "Open Dashboard", href: "/dashboard" },
            });
            addNotification({
                type: "success",
                title: "PersonaPlex-7B Loaded",
                body: "The personaplex-7b-v1 model is online and ready for inference.",
            });
            addNotification({
                type: "info",
                title: "Voice Marketplace Available",
                body: "Browse curated neural voices in the marketplace and activate them for your sessions.",
                action: { label: "Browse Voices", href: "/voice/marketplace" },
            });
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    // Close on outside click
    useEffect(() => {
        const handler = (e: MouseEvent) => {
            if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
                setIsOpen(false);
            }
        };
        if (isOpen) {
            document.addEventListener("mousedown", handler);
        }
        return () => document.removeEventListener("mousedown", handler);
    }, [isOpen]);

    return (
        <div className="relative" ref={panelRef}>
            {/* Bell Trigger */}
            <Button
                variant="ghost"
                size="icon"
                className="relative rounded-xl hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-500"
                onClick={() => setIsOpen(!isOpen)}
                aria-label="Notifications"
            >
                <Bell className="h-5 w-5" />
                {unreadCount > 0 && (
                    <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 text-[9px] font-black text-white shadow-lg shadow-red-500/30 animate-in zoom-in">
                        {unreadCount > 9 ? "9+" : unreadCount}
                    </span>
                )}
            </Button>

            {/* Dropdown Panel */}
            {isOpen && (
                <div className="absolute right-0 top-full z-50 mt-2 w-[420px] max-h-[520px] rounded-2xl border border-zinc-200 bg-white shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 overflow-hidden animate-in slide-in-from-top-2 fade-in duration-200">
                    {/* Header */}
                    <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-3 dark:border-zinc-800">
                        <div className="flex items-center gap-2">
                            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                                Notifications
                            </h3>
                            {unreadCount > 0 && (
                                <span className="rounded-full bg-red-500/10 px-2 py-0.5 text-[10px] font-black text-red-600">
                                    {unreadCount} new
                                </span>
                            )}
                        </div>
                        <div className="flex items-center gap-1">
                            {unreadCount > 0 && (
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    className="h-7 gap-1 text-[10px] font-bold uppercase tracking-wider text-zinc-400 hover:text-brand"
                                    onClick={markAllAsRead}
                                >
                                    <CheckCheck className="h-3 w-3" />
                                    Read all
                                </Button>
                            )}
                            {notifications.length > 0 && (
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    className="h-7 gap-1 text-[10px] font-bold uppercase tracking-wider text-zinc-400 hover:text-red-500"
                                    onClick={clearAll}
                                >
                                    <Trash2 className="h-3 w-3" />
                                    Clear
                                </Button>
                            )}
                        </div>
                    </div>

                    {/* Body */}
                    <div className="max-h-[420px] overflow-y-auto">
                        {notifications.length === 0 ? (
                            <div className="flex flex-col items-center justify-center py-16 opacity-40">
                                <Bell className="mb-2 h-10 w-10" />
                                <p className="text-sm font-bold">All clear</p>
                                <p className="text-xs text-zinc-400">No notifications yet</p>
                            </div>
                        ) : (
                            notifications.map((notification) => (
                                <NotificationRow
                                    key={notification.id}
                                    notification={notification}
                                    onRead={() => markAsRead(notification.id)}
                                    onRemove={() => removeNotification(notification.id)}
                                    onAction={(href) => {
                                        setIsOpen(false);
                                        markAsRead(notification.id);
                                        navigate(href);
                                    }}
                                />
                            ))
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}

function NotificationRow({
    notification,
    onRead,
    onRemove,
    onAction,
}: {
    notification: AppNotification;
    onRead: () => void;
    onRemove: () => void;
    onAction: (href: string) => void;
}): JSX.Element {
    const config = typeConfig[notification.type];
    const Icon = config.icon;

    return (
        <div
            className={[
                "group flex gap-3 border-b border-zinc-100 px-4 py-3 transition-colors dark:border-zinc-800/50",
                notification.read
                    ? "bg-transparent opacity-60"
                    : "bg-zinc-50/50 dark:bg-zinc-800/20",
            ].join(" ")}
        >
            <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${config.bg} ${config.color}`}>
                <Icon className="h-4 w-4" />
            </div>

            <div className="flex-1 min-w-0">
                <div className="flex items-start justify-between gap-2">
                    <div className="flex-1 min-w-0">
                        <p className="text-sm font-bold text-zinc-900 dark:text-zinc-100 truncate">
                            {notification.title}
                        </p>
                        <p className="mt-0.5 text-xs text-zinc-500 leading-relaxed">
                            {notification.body}
                        </p>
                    </div>
                    <span className="shrink-0 text-[10px] font-bold text-zinc-400">
                        {timeAgo(notification.timestamp)}
                    </span>
                </div>

                {/* Action + controls */}
                <div className="mt-2 flex items-center gap-2">
                    {notification.action && (
                        <button
                            onClick={() => onAction(notification.action!.href)}
                            className="flex items-center gap-1 rounded-lg bg-brand/10 px-2.5 py-1 text-[10px] font-bold text-brand transition-colors hover:bg-brand/20"
                        >
                            {notification.action.label}
                            <ArrowRight className="h-2.5 w-2.5" />
                        </button>
                    )}

                    <div className="ml-auto flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
                        {!notification.read && (
                            <button
                                onClick={onRead}
                                className="flex h-6 w-6 items-center justify-center rounded-md text-zinc-400 hover:bg-zinc-200 hover:text-emerald-600 dark:hover:bg-zinc-700"
                                aria-label="Mark as read"
                            >
                                <Check className="h-3 w-3" />
                            </button>
                        )}
                        <button
                            onClick={onRemove}
                            className="flex h-6 w-6 items-center justify-center rounded-md text-zinc-400 hover:bg-red-100 hover:text-red-500 dark:hover:bg-red-900/20"
                            aria-label="Remove notification"
                        >
                            <X className="h-3 w-3" />
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}
