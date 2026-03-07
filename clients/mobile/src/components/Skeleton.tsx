import { StyleSheet, View } from "react-native";

interface SkeletonProps {
  width?: number | string;
  height?: number;
  borderRadius?: number;
  style?: object;
}

export function Skeleton({ width = "100%", height = 20, borderRadius = 8, style }: SkeletonProps) {
  return (
    <View
      style={[
        styles.skeleton,
        { width, height, borderRadius },
        style,
      ]}
    />
  );
}

export function ConversationListSkeleton() {
  return (
    <View style={styles.listContainer}>
      {[1, 2, 3, 4, 5].map((i) => (
        <View key={i} style={styles.item}>
          <Skeleton width="70%" height={18} borderRadius={6} />
          <View style={styles.metaRow}>
            <Skeleton width={100} height={12} borderRadius={4} />
          </View>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  skeleton: {
    backgroundColor: "#263756",
  },
  listContainer: {
    gap: 10,
  },
  item: {
    borderWidth: 1,
    borderColor: "#263756",
    borderRadius: 12,
    backgroundColor: "#101b2f",
    padding: 12,
  },
  metaRow: {
    marginTop: 8,
  },
});
