export interface VoicePreferences {
  voiceName: string;
  voiceProfileId?: string;
  speechRate: number;
  speechPitch: number;
  autoPlayResponses: boolean;
}

export type ThemeMode = "light" | "dark" | "system";
