import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import { createEncryptedStorage } from "@/lib/security/encryptedStorage";
import type { AuthSession } from "@/types/auth";

interface AuthState {
  session: AuthSession | null;
  hydrationComplete: boolean;
  setSession: (session: AuthSession) => void;
  clearSession: () => void;
  markHydrated: () => void;
}

const encryptedStorage = createJSONStorage(() => createEncryptedStorage("voiceforge.auth"));

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      session: null,
      hydrationComplete: false,
      setSession: (session) => set({ session }),
      clearSession: () => set({ session: null }),
      markHydrated: () => set({ hydrationComplete: true }),
    }),
    {
      name: "session",
      storage: encryptedStorage,
      partialize: (state) => ({ session: state.session, hydrationComplete: false }),
      onRehydrateStorage: () => (state) => {
        state?.markHydrated();
      },
    },
  ),
);

export function getAccessToken(): string | null {
  return useAuthStore.getState().session?.accessToken ?? null;
}

export function isAuthenticated(): boolean {
  const session = useAuthStore.getState().session;
  if (!session) return false;
  return Date.parse(session.expiresAt) > Date.now();
}
