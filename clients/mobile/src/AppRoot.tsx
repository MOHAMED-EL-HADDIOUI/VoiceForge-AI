import { useEffect, useState } from "react";
import { NavigationContainer } from "@react-navigation/native";
import { SafeAreaView, StyleSheet, Text, View } from "react-native";
import * as LocalAuthentication from "expo-local-authentication";

import { ToastProvider } from "./components/ToastProvider";
import { RootNavigator } from "./navigation/RootNavigator";
import {
  configureNotificationHandler,
  requestNotificationPermissions,
} from "./services/notifications";


export function AppRoot() {
  const [ready, setReady] = useState(false);
  const [locked, setLocked] = useState(true);

  useEffect(() => {
    configureNotificationHandler();
    void requestNotificationPermissions();
  }, []);

  useEffect(() => {
    let mounted = true;
    (async () => {
      const hasHardware = await LocalAuthentication.hasHardwareAsync();
      const isEnrolled = hasHardware && (await LocalAuthentication.isEnrolledAsync());
      if (!hasHardware || !isEnrolled) {
        if (mounted) {
          setLocked(false);
          setReady(true);
        }
        return;
      }

      const result = await LocalAuthentication.authenticateAsync({
        promptMessage: "Unlock VoiceForge Mobile",
      });
      if (mounted) {
        setLocked(!result.success);
        setReady(true);
      }
    })().catch(() => {
      if (mounted) {
        setLocked(false);
        setReady(true);
      }
    });

    return () => {
      mounted = false;
    };
  }, []);

  if (!ready) {
    return (
      <SafeAreaView style={styles.screen}>
        <View style={styles.center}>
          <Text style={styles.title}>VoiceForge Mobile</Text>
          <Text style={styles.subtitle}>Initializing...</Text>
        </View>
      </SafeAreaView>
    );
  }

  if (locked) {
    return (
      <SafeAreaView style={styles.screen}>
        <View style={styles.center}>
          <Text style={styles.title}>VoiceForge Mobile</Text>
          <Text style={styles.subtitle}>Biometric authentication failed.</Text>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <ToastProvider>
      <NavigationContainer>
        <RootNavigator />
      </NavigationContainer>
    </ToastProvider>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: "#0b1220",
  },
  center: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  title: {
    color: "#f4f7ff",
    fontSize: 24,
    fontWeight: "700",
  },
  subtitle: {
    marginTop: 8,
    color: "#8ea0bf",
    fontSize: 14,
  },
});
