import { useNavigate } from "react-router-dom";
import { LogOut, Mic2, Moon, PanelLeftClose, PanelLeftOpen, Sun, Settings, Sparkles, LayoutGrid, BarChart3, PlusCircle, Home, User, Command, Building2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
  DropdownMenuSeparator,
  DropdownMenuLabel,
} from "@/components/ui/dropdown-menu";
import { useAuthStore } from "@/store/auth-store";
import { usePreferencesStore } from "@/store/preferences-store";

interface HeaderProps {
  title: string;
  onLogout: () => Promise<void>;
  onOpenMobileSidebar: () => void;
}

export function Header({ title, onLogout, onOpenMobileSidebar }: HeaderProps): JSX.Element {
  const navigate = useNavigate();
  const userName = useAuthStore((state) => state.session?.user.email?.split('@')[0] ?? "User");
  const email = useAuthStore((state) => state.session?.user.email ?? "unknown@voiceforge");
  const theme = usePreferencesStore((state) => state.theme);
  const setTheme = usePreferencesStore((state) => state.setTheme);
  const sidebarCollapsed = usePreferencesStore((state) => state.sidebarCollapsed);
  const toggleSidebar = usePreferencesStore((state) => state.toggleSidebar);

  return (
    <header className="flex h-16 items-center justify-between border-b border-zinc-200 bg-white/80 px-6 backdrop-blur-xl dark:border-zinc-800 dark:bg-zinc-950/80 z-20">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="icon"
          type="button"
          className="md:hidden hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-xl"
          aria-label="Open conversations"
          onClick={onOpenMobileSidebar}
        >
          <PanelLeftOpen className="h-5 w-5" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          type="button"
          className="hidden md:inline-flex hover:bg-zinc-100 dark:hover:bg-zinc-800 rounded-xl transition-all"
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={toggleSidebar}
        >
          {sidebarCollapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
        </Button>

        <div className="h-6 w-[1px] bg-zinc-200 dark:bg-zinc-800 hidden md:block" />

        <div className="flex flex-col -space-y-0.5">
          <span className="text-[10px] font-black uppercase tracking-[0.2em] text-brand italic">Neural Node</span>
          <h1 className="text-sm font-black tracking-tight text-zinc-900 dark:text-zinc-100 truncate max-w-[200px]">{title}</h1>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          type="button"
          className="rounded-xl hover:bg-zinc-100 dark:hover:bg-zinc-800 text-zinc-500"
          aria-label="Toggle theme"
          onClick={() => {
            setTheme(theme === "dark" ? "light" : "dark");
          }}
        >
          {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </Button>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" className="h-10 px-2 rounded-xl hover:bg-zinc-100 dark:hover:bg-zinc-800 gap-2 border border-transparent hover:border-zinc-200 dark:hover:border-zinc-700 transition-all">
              <div className="h-8 w-8 rounded-lg bg-brand flex items-center justify-center text-white font-black text-xs shadow-lg shadow-brand/20">
                {userName.substring(0, 1).toUpperCase()}
              </div>
              <span className="text-xs font-bold text-zinc-700 dark:text-zinc-300 hidden sm:inline-block truncate max-w-[100px]">{userName}</span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56 p-2 rounded-2xl border-zinc-200 dark:border-zinc-800">
            <DropdownMenuLabel className="px-2 py-1.5">
              <p className="text-[10px] font-black uppercase tracking-widest text-zinc-400">Authenticated Identity</p>
              <p className="text-xs font-bold truncate text-zinc-900 dark:text-zinc-100">{email}</p>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/dashboard")}>
              <Home className="h-4 w-4 text-brand" />
              <span className="font-semibold text-sm">Dashboard</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/profile")}>
              <User className="h-4 w-4" />
              <span className="font-semibold text-sm">Profile</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/voice/marketplace")}>
              <Sparkles className="h-4 w-4 text-purple-500" />
              <span className="font-semibold text-sm">Marketplace</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/voice/cloning")}>
              <Mic2 className="h-4 w-4 text-brand" />
              <span className="font-semibold text-sm">Voice Cloning Lab</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/voice/my-profiles")}>
              <LayoutGrid className="h-4 w-4" />
              <span className="font-semibold text-sm">Vocal Library</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/voice/create")}>
              <PlusCircle className="h-4 w-4" />
              <span className="font-semibold text-sm">Synthesize Voice</span>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/analytics")}>
              <BarChart3 className="h-4 w-4" />
              <span className="font-semibold text-sm">Neural Analytics</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/analytics/organization-usage")}>
              <Building2 className="h-4 w-4" />
              <span className="font-semibold text-sm">Org Usage</span>
            </DropdownMenuItem>
            <DropdownMenuItem className="rounded-xl gap-2 cursor-pointer" onSelect={() => navigate("/settings")}>
              <Settings className="h-4 w-4" />
              <span className="font-semibold text-sm">Client Config</span>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              className="rounded-xl gap-2 cursor-pointer text-zinc-400"
              onSelect={() => {
                window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
              }}
            >
              <Command className="h-4 w-4" />
              <span className="font-semibold text-sm flex-1">Command Palette</span>
              <kbd className="rounded border border-zinc-200 bg-zinc-100 px-1.5 py-0.5 text-[10px] font-bold dark:border-zinc-700 dark:bg-zinc-800">
                Ctrl+K
              </kbd>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              className="rounded-xl gap-2 cursor-pointer text-red-500 focus:text-red-500 focus:bg-red-50"
              onSelect={() => {
                void onLogout();
              }}
            >
              <LogOut className="h-4 w-4" />
              <span className="font-semibold text-sm">Disconnect</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
