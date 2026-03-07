import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
    MessageSquare,
    Search,
    Settings,
    BarChart3,
    Sparkles,
    Mic2,
    Plus,
    LayoutGrid,
    Home,
    Command,
    ArrowRight,
    Hash,
    Building2,
} from "lucide-react";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useChatStore } from "@/store/chat-store";

interface CommandItem {
    id: string;
    label: string;
    description: string;
    icon: React.ComponentType<{ className?: string }>;
    action: () => void;
    keywords: string[];
    section: string;
}

export function CommandPalette(): JSX.Element {
    const navigate = useNavigate();
    const [isOpen, setIsOpen] = useState(false);
    const [query, setQuery] = useState("");
    const [selectedIndex, setSelectedIndex] = useState(0);
    const inputRef = useRef<HTMLInputElement>(null);
    const listRef = useRef<HTMLDivElement>(null);

    const conversations = useChatStore((s) => s.conversations);
    const orderedIds = useChatStore((s) => s.orderedConversationIds);
    const createConversation = useChatStore((s) => s.createConversation);

    const staticCommands = useMemo<CommandItem[]>(
        () => [
            {
                id: "nav-dashboard",
                label: "Dashboard",
                description: "Go to home dashboard",
                icon: Home,
                action: () => navigate("/dashboard"),
                keywords: ["home", "dashboard", "start"],
                section: "Navigation",
            },
            {
                id: "nav-chat",
                label: "Voice Chat",
                description: "Open chat interface",
                icon: MessageSquare,
                action: () => navigate("/chat"),
                keywords: ["chat", "message", "talk", "conversation"],
                section: "Navigation",
            },
            {
                id: "nav-marketplace",
                label: "Voice Marketplace",
                description: "Browse and activate voice profiles",
                icon: Sparkles,
                action: () => navigate("/voice/marketplace"),
                keywords: ["voice", "marketplace", "browse", "profile"],
                section: "Navigation",
            },
            {
                id: "nav-voice-cloning",
                label: "Voice Cloning Lab",
                description: "Clone voices and run synthesis",
                icon: Mic2,
                action: () => navigate("/voice/cloning"),
                keywords: ["voice", "clone", "cloning", "lab", "synthesize"],
                section: "Navigation",
            },
            {
                id: "nav-my-profiles",
                label: "My Voices",
                description: "Manage your voice profiles",
                icon: LayoutGrid,
                action: () => navigate("/voice/my-profiles"),
                keywords: ["my", "voices", "profiles", "library"],
                section: "Navigation",
            },
            {
                id: "nav-create-voice",
                label: "Create Voice",
                description: "Synthesize a new voice profile",
                icon: Mic2,
                action: () => navigate("/voice/create"),
                keywords: ["create", "new", "voice", "synthesize"],
                section: "Navigation",
            },
            {
                id: "nav-analytics",
                label: "Analytics",
                description: "View usage metrics and insights",
                icon: BarChart3,
                action: () => navigate("/analytics"),
                keywords: ["analytics", "metrics", "stats", "usage"],
                section: "Navigation",
            },
            {
                id: "nav-org-usage",
                label: "Organization Usage",
                description: "Inspect org member usage and cost",
                icon: Building2,
                action: () => navigate("/analytics/organization-usage"),
                keywords: ["organization", "org", "usage", "billing", "admin"],
                section: "Navigation",
            },
            {
                id: "nav-settings",
                label: "Settings",
                description: "Configure preferences and security",
                icon: Settings,
                action: () => navigate("/settings"),
                keywords: ["settings", "config", "preferences", "theme"],
                section: "Navigation",
            },
            {
                id: "action-new-chat",
                label: "New Conversation",
                description: "Start a fresh neural dialogue",
                icon: Plus,
                action: () => {
                    const id = createConversation();
                    navigate(`/chat/${id}`);
                },
                keywords: ["new", "create", "start", "fresh", "conversation"],
                section: "Actions",
            },
        ],
        [navigate, createConversation]
    );

    const conversationCommands = useMemo<CommandItem[]>(() => {
        return orderedIds
            .slice(0, 10)
            .map((id) => conversations[id])
            .filter(Boolean)
            .map((convo) => ({
                id: `convo-${convo.id}`,
                label: convo.title || "Untitled conversation",
                description: `${convo.messages.length} messages`,
                icon: Hash,
                action: () => navigate(`/chat/${convo.id}`),
                keywords: [convo.title?.toLowerCase() ?? "", "conversation", "thread"],
                section: "Recent Threads",
            }));
    }, [orderedIds, conversations, navigate]);

    const allCommands = useMemo(
        () => [...staticCommands, ...conversationCommands],
        [staticCommands, conversationCommands]
    );

    const filteredCommands = useMemo(() => {
        if (!query.trim()) return allCommands;
        const q = query.toLowerCase();
        return allCommands.filter(
            (cmd) =>
                cmd.label.toLowerCase().includes(q) ||
                cmd.description.toLowerCase().includes(q) ||
                cmd.keywords.some((kw) => kw.includes(q))
        );
    }, [allCommands, query]);

    const groupedCommands = useMemo(() => {
        const groups: Record<string, CommandItem[]> = {};
        for (const cmd of filteredCommands) {
            (groups[cmd.section] ??= []).push(cmd);
        }
        return groups;
    }, [filteredCommands]);

    const flatFiltered = useMemo(() => filteredCommands, [filteredCommands]);

    useEffect(() => {
        setSelectedIndex(0);
    }, [query]);

    useEffect(() => {
        const handler = (e: KeyboardEvent) => {
            if ((e.metaKey || e.ctrlKey) && e.key === "k") {
                e.preventDefault();
                setIsOpen((prev) => !prev);
            }
        };
        window.addEventListener("keydown", handler);
        return () => window.removeEventListener("keydown", handler);
    }, []);

    useEffect(() => {
        if (isOpen) {
            setTimeout(() => inputRef.current?.focus(), 50);
        } else {
            setQuery("");
            setSelectedIndex(0);
        }
    }, [isOpen]);

    const executeCommand = useCallback(
        (cmd: CommandItem) => {
            setIsOpen(false);
            cmd.action();
        },
        []
    );

    const handleKeyDown = useCallback(
        (e: React.KeyboardEvent) => {
            if (e.key === "ArrowDown") {
                e.preventDefault();
                setSelectedIndex((prev) => Math.min(prev + 1, flatFiltered.length - 1));
            } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setSelectedIndex((prev) => Math.max(prev - 1, 0));
            } else if (e.key === "Enter") {
                e.preventDefault();
                const cmd = flatFiltered[selectedIndex];
                if (cmd) executeCommand(cmd);
            } else if (e.key === "Escape") {
                setIsOpen(false);
            }
        },
        [flatFiltered, selectedIndex, executeCommand]
    );

    return (
        <Dialog open={isOpen} onOpenChange={setIsOpen}>
            <DialogContent className="max-w-lg p-0 rounded-2xl border-zinc-300 dark:border-zinc-700 shadow-2xl overflow-hidden bg-white dark:bg-zinc-900">
                <DialogTitle className="sr-only">Command Palette</DialogTitle>

                {/* Search Input */}
                <div className="flex items-center gap-3 border-b border-zinc-200 px-4 dark:border-zinc-800">
                    <Search className="h-4 w-4 shrink-0 text-zinc-400" />
                    <input
                        ref={inputRef}
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder="Type a command or search..."
                        className="h-14 w-full bg-transparent text-sm font-medium text-zinc-900 placeholder:text-zinc-400 focus:outline-none dark:text-zinc-100"
                    />
                    <kbd className="hidden sm:flex items-center gap-0.5 rounded-md border border-zinc-200 bg-zinc-100 px-1.5 py-0.5 text-[10px] font-bold text-zinc-500 dark:border-zinc-700 dark:bg-zinc-800">
                        ESC
                    </kbd>
                </div>

                {/* Results */}
                <div ref={listRef} className="max-h-[400px] overflow-auto p-2">
                    {flatFiltered.length === 0 ? (
                        <div className="flex flex-col items-center justify-center py-12 opacity-50">
                            <Search className="mb-2 h-8 w-8" />
                            <p className="text-sm font-bold">No results</p>
                            <p className="text-xs text-zinc-400">Try a different query</p>
                        </div>
                    ) : (
                        Object.entries(groupedCommands).map(([section, items]) => (
                            <div key={section} className="mb-2">
                                <p className="px-3 py-1.5 text-[10px] font-black uppercase tracking-[0.2em] text-zinc-400">
                                    {section}
                                </p>
                                {items.map((cmd) => {
                                    const globalIndex = flatFiltered.indexOf(cmd);
                                    const isSelected = globalIndex === selectedIndex;
                                    const Icon = cmd.icon;

                                    return (
                                        <button
                                            key={cmd.id}
                                            onClick={() => executeCommand(cmd)}
                                            onMouseEnter={() => setSelectedIndex(globalIndex)}
                                            className={[
                                                "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors",
                                                isSelected
                                                    ? "bg-brand/10 text-brand"
                                                    : "text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800",
                                            ].join(" ")}
                                        >
                                            <div
                                                className={[
                                                    "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition-colors",
                                                    isSelected
                                                        ? "bg-brand text-white"
                                                        : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800",
                                                ].join(" ")}
                                            >
                                                <Icon className="h-4 w-4" />
                                            </div>
                                            <div className="flex-1 overflow-hidden">
                                                <p className="truncate text-sm font-bold">{cmd.label}</p>
                                                <p className="truncate text-[10px] text-zinc-400">{cmd.description}</p>
                                            </div>
                                            {isSelected && <ArrowRight className="h-3 w-3 shrink-0 opacity-50" />}
                                        </button>
                                    );
                                })}
                            </div>
                        ))
                    )}
                </div>

                {/* Footer */}
                <div className="flex items-center justify-between border-t border-zinc-200 px-4 py-2 dark:border-zinc-800">
                    <div className="flex items-center gap-3 text-[10px] text-zinc-400">
                        <span className="flex items-center gap-1">
                            <kbd className="rounded border border-zinc-200 bg-zinc-100 px-1 py-0.5 font-bold dark:border-zinc-700 dark:bg-zinc-800">
                                UP/DN
                            </kbd>
                            Navigate
                        </span>
                        <span className="flex items-center gap-1">
                            <kbd className="rounded border border-zinc-200 bg-zinc-100 px-1 py-0.5 font-bold dark:border-zinc-700 dark:bg-zinc-800">
                                ENTER
                            </kbd>
                            Select
                        </span>
                    </div>
                    <div className="flex items-center gap-1 text-[10px] font-bold text-zinc-400">
                        <Command className="h-3 w-3" />
                        <span>K</span>
                    </div>
                </div>
            </DialogContent>
        </Dialog>
    );
}

