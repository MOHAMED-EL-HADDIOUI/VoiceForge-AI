import { StyleSheet, Text, View } from "react-native";


interface ConnectionBannerProps {
  status: string;
}

export function ConnectionBanner({ status }: ConnectionBannerProps) {
  return (
    <View style={styles.banner}>
      <Text style={styles.label}>{status}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    borderWidth: 1,
    borderColor: "#2b3a56",
    borderRadius: 10,
    backgroundColor: "#0f1829",
    paddingHorizontal: 10,
    paddingVertical: 8,
    marginBottom: 10,
  },
  label: {
    color: "#9fb3d8",
    fontSize: 12,
    fontWeight: "600",
  },
});
