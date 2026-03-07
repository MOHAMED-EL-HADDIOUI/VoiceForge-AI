import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";


interface ComposerProps {
  value: string;
  disabled: boolean;
  isStreaming: boolean;
  isRecording: boolean;
  onChange: (value: string) => void;
  onSendRest: () => void;
  onSendStream: () => void;
  onToggleRecording: () => void;
  onStopStream: () => void;
}

export function Composer({
  value,
  disabled,
  isStreaming,
  isRecording,
  onChange,
  onSendRest,
  onSendStream,
  onToggleRecording,
  onStopStream,
}: ComposerProps) {
  const canSend = value.trim().length > 0 && !disabled && !isStreaming;

  return (
    <View style={styles.wrapper}>
      <TextInput
        style={styles.input}
        value={value}
        onChangeText={onChange}
        placeholder="Say something..."
        placeholderTextColor="#7082a6"
        multiline
      />
      <View style={styles.row}>
        <Pressable
          style={({ pressed }) => [
            styles.button,
            pressed && styles.buttonPressed,
            !canSend && styles.buttonDisabled,
          ]}
          disabled={!canSend}
          onPress={onSendRest}
        >
          <Text style={styles.buttonText}>Send REST</Text>
        </Pressable>
        <Pressable
          style={({ pressed }) => [
            styles.button,
            pressed && styles.buttonPressed,
            !canSend && styles.buttonDisabled,
          ]}
          disabled={!canSend}
          onPress={onSendStream}
        >
          <Text style={styles.buttonText}>Send Stream</Text>
        </Pressable>
      </View>
      <View style={styles.row}>
        <Pressable style={({ pressed }) => [styles.secondaryButton, pressed && styles.buttonPressed]} onPress={onToggleRecording}>
          <Text style={styles.secondaryText}>{isRecording ? "Stop Mic" : "Record Mic"}</Text>
        </Pressable>
        <Pressable style={({ pressed }) => [styles.secondaryButton, pressed && styles.buttonPressed]} onPress={onStopStream}>
          <Text style={styles.secondaryText}>Stop Stream</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    borderTopWidth: 1,
    borderTopColor: "#24324b",
    paddingTop: 10,
    paddingBottom: 6,
  },
  input: {
    minHeight: 76,
    borderWidth: 1,
    borderColor: "#2d3a52",
    borderRadius: 10,
    color: "#e7edff",
    padding: 10,
    marginBottom: 10,
  },
  row: {
    flexDirection: "row",
    gap: 8,
    marginBottom: 8,
  },
  button: {
    flex: 1,
    backgroundColor: "#2f6df6",
    borderRadius: 10,
    paddingVertical: 10,
    alignItems: "center",
  },
  buttonDisabled: {
    opacity: 0.45,
  },
  buttonPressed: {
    opacity: 0.82,
  },
  buttonText: {
    color: "#ffffff",
    fontWeight: "700",
  },
  secondaryButton: {
    flex: 1,
    borderWidth: 1,
    borderColor: "#2d3a52",
    borderRadius: 10,
    paddingVertical: 10,
    alignItems: "center",
  },
  secondaryText: {
    color: "#c8d6ff",
    fontWeight: "600",
  },
});
