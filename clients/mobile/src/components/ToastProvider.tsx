import { type ReactNode, createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Animated, StyleSheet, Text, View } from "react-native";

type ToastTone = "info" | "success" | "error";

interface ToastInput {
  message: string;
  tone?: ToastTone;
  durationMs?: number;
}

interface ToastItem {
  id: number;
  message: string;
  tone: ToastTone;
  durationMs: number;
}

interface ToastContextValue {
  showToast: (input: ToastInput) => void;
}

const DEFAULT_DURATION_MS = 2800;
const MIN_DURATION_MS = 1200;

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [queue, setQueue] = useState<ToastItem[]>([]);
  const [activeToast, setActiveToast] = useState<ToastItem | null>(null);
  const opacity = useRef(new Animated.Value(0)).current;
  const translateY = useRef(new Animated.Value(-16)).current;
  const nextId = useRef(0);

  const showToast = useCallback((input: ToastInput) => {
    const message = input.message.trim();
    if (!message) {
      return;
    }
    nextId.current += 1;
    setQueue((current) => [
      ...current,
      {
        id: nextId.current,
        message,
        tone: input.tone ?? "info",
        durationMs: Math.max(MIN_DURATION_MS, input.durationMs ?? DEFAULT_DURATION_MS),
      },
    ]);
  }, []);

  const dismissActiveToast = useCallback(() => {
    Animated.parallel([
      Animated.timing(opacity, {
        toValue: 0,
        duration: 140,
        useNativeDriver: true,
      }),
      Animated.timing(translateY, {
        toValue: -12,
        duration: 140,
        useNativeDriver: true,
      }),
    ]).start(() => {
      setActiveToast(null);
      opacity.setValue(0);
      translateY.setValue(-16);
    });
  }, [opacity, translateY]);

  useEffect(() => {
    if (activeToast || queue.length === 0) {
      return;
    }
    const [next, ...remaining] = queue;
    setQueue(remaining);
    setActiveToast(next);
  }, [activeToast, queue]);

  useEffect(() => {
    if (!activeToast) {
      return;
    }
    Animated.parallel([
      Animated.timing(opacity, {
        toValue: 1,
        duration: 180,
        useNativeDriver: true,
      }),
      Animated.timing(translateY, {
        toValue: 0,
        duration: 180,
        useNativeDriver: true,
      }),
    ]).start();

    const timer = setTimeout(() => {
      dismissActiveToast();
    }, activeToast.durationMs);

    return () => {
      clearTimeout(timer);
    };
  }, [activeToast, dismissActiveToast, opacity, translateY]);

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <View pointerEvents="none" style={styles.overlay}>
        {activeToast ? (
          <Animated.View
            style={[
              styles.toast,
              activeToast.tone === "success"
                ? styles.toastSuccess
                : activeToast.tone === "error"
                  ? styles.toastError
                  : styles.toastInfo,
              {
                opacity,
                transform: [{ translateY }],
              },
            ]}
          >
            <Text style={styles.toastLabel}>{activeToast.message}</Text>
          </Animated.View>
        ) : null}
      </View>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return context;
}

const styles = StyleSheet.create({
  overlay: {
    position: "absolute",
    top: 10,
    left: 10,
    right: 10,
    zIndex: 50,
    alignItems: "center",
  },
  toast: {
    width: "100%",
    borderRadius: 10,
    borderWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  toastInfo: {
    backgroundColor: "#152644",
    borderColor: "#2f446d",
  },
  toastSuccess: {
    backgroundColor: "#143327",
    borderColor: "#2f6846",
  },
  toastError: {
    backgroundColor: "#3f1a24",
    borderColor: "#7e3647",
  },
  toastLabel: {
    color: "#ecf3ff",
    fontSize: 12,
    fontWeight: "700",
  },
});
