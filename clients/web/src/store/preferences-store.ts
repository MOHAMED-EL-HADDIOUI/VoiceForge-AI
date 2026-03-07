import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import type { ThemeMode, VoicePreferences } from "@/types/preferences";

interface PreferencesState {
  theme: ThemeMode;
  sidebarCollapsed: boolean;
  apiKeyOverride: string;
  voice: VoicePreferences;
  setTheme: (theme: ThemeMode) => void;
  toggleSidebar: () => void;
  setApiKeyOverride: (value: string) => void;
  setVoicePreferences: (value: Partial<VoicePreferences>) => void;
}

const defaultVoice: VoicePreferences = {
  voiceName: "",
  speechRate: 1,
  speechPitch: 1,
  autoPlayResponses: false,
};

export const usePreferencesStore = create<PreferencesState>()(
  persist(
    (set) => ({
      theme: "system",
      sidebarCollapsed: false,
      apiKeyOverride: "",
      voice: defaultVoice,
      setTheme: (theme) => set({ theme }),
      toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
      setApiKeyOverride: (value) => set({ apiKeyOverride: value }),
      setVoicePreferences: (value) =>
        set((state) => ({
          voice: {
            ...state.voice,
            ...value,
          },
        })),
    }),
    {
      name: "voiceforge.preferences",
      storage: createJSONStorage(() => window.localStorage),
    },
  ),
);
