import { beforeEach, describe, expect, it } from "vitest";

import { usePreferencesStore } from "@/store/preferences-store";

describe("preferences store", () => {
  beforeEach(() => {
    usePreferencesStore.setState({
      theme: "system",
      sidebarCollapsed: false,
      apiKeyOverride: "",
      voice: {
        voiceName: "",
        speechRate: 1,
        speechPitch: 1,
        autoPlayResponses: false,
      },
    });
  });

  it("updates theme, sidebar state, and api key override", () => {
    usePreferencesStore.getState().setTheme("dark");
    usePreferencesStore.getState().toggleSidebar();
    usePreferencesStore.getState().setApiKeyOverride("org-key");

    expect(usePreferencesStore.getState().theme).toBe("dark");
    expect(usePreferencesStore.getState().sidebarCollapsed).toBe(true);
    expect(usePreferencesStore.getState().apiKeyOverride).toBe("org-key");
  });

  it("merges partial voice preferences without dropping existing values", () => {
    usePreferencesStore.getState().setVoicePreferences({
      voiceName: "Orion",
      speechRate: 1.25,
    });

    expect(usePreferencesStore.getState().voice).toEqual({
      voiceName: "Orion",
      speechRate: 1.25,
      speechPitch: 1,
      autoPlayResponses: false,
    });

    usePreferencesStore.getState().setVoicePreferences({
      speechPitch: 0.8,
      autoPlayResponses: true,
    });

    expect(usePreferencesStore.getState().voice).toEqual({
      voiceName: "Orion",
      speechRate: 1.25,
      speechPitch: 0.8,
      autoPlayResponses: true,
    });
  });
});
