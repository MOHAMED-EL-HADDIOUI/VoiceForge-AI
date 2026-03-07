import * as Notifications from "expo-notifications";


export function configureNotificationHandler(): void {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowAlert: true,
      shouldPlaySound: false,
      shouldSetBadge: false,
      shouldShowBanner: true,
      shouldShowList: true,
    }),
  });
}

export async function requestNotificationPermissions(): Promise<void> {
  await Notifications.requestPermissionsAsync();
}

export async function notifyAssistantMessage(text: string): Promise<void> {
  const trimmed = text.trim();
  if (!trimmed) {
    return;
  }
  await Notifications.scheduleNotificationAsync({
    content: {
      title: "VoiceForge Response",
      body: trimmed.slice(0, 120),
    },
    trigger: null,
  });
}
