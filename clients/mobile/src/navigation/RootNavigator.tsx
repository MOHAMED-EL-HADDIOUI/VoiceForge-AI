import { createNativeStackNavigator } from "@react-navigation/native-stack";

import { ConversationDetailScreen } from "../screens/ConversationDetailScreen";
import { ConversationsScreen } from "../screens/ConversationsScreen";
import { OrganizationUsageScreen } from "../screens/OrganizationUsageScreen";
import { VoiceToolsScreen } from "../screens/VoiceToolsScreen";
import type { RootStackParamList } from "./types";


const Stack = createNativeStackNavigator<RootStackParamList>();

export function RootNavigator() {
  return (
    <Stack.Navigator
      initialRouteName="Conversations"
      screenOptions={{
        headerStyle: { backgroundColor: "#0f1829" },
        headerTintColor: "#f6f9ff",
        headerTitleStyle: { fontWeight: "700" },
        contentStyle: { backgroundColor: "#0b1220" },
      }}
    >
      <Stack.Screen name="Conversations" component={ConversationsScreen} options={{ title: "VoiceForge" }} />
      <Stack.Screen
        name="ConversationDetail"
        component={ConversationDetailScreen}
        options={({ route }) => ({
          title: route.params?.title || "Conversation",
        })}
      />
      <Stack.Screen
        name="VoiceTools"
        component={VoiceToolsScreen}
        options={{ title: "Voice Tools" }}
      />
      <Stack.Screen
        name="OrganizationUsage"
        component={OrganizationUsageScreen}
        options={{ title: "Org Usage" }}
      />
    </Stack.Navigator>
  );
}
