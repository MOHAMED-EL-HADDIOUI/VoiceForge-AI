import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";

import { ConversationsScreen } from "./ConversationsScreen";

const mockNavigate = jest.fn();
const mockShowToast = jest.fn();
const mockListConversations = jest.fn();
const mockLoadConversationPreviews = jest.fn();
const mockSaveConversationPreviews = jest.fn();

jest.mock("@react-navigation/native", () => ({
  useFocusEffect: (callback: () => void) => {
    const React = require("react");
    React.useEffect(() => {
      callback();
    }, [callback]);
  },
}));

jest.mock("../components/ToastProvider", () => ({
  useToast: () => ({
    showToast: mockShowToast,
  }),
}));

jest.mock("../services/voiceforge", () => ({
  getVoiceForgeClient: () => ({
    listConversations: mockListConversations,
  }),
}));

jest.mock("../storage", () => ({
  loadConversationPreviews: (...args: unknown[]) => mockLoadConversationPreviews(...args),
  saveConversationPreviews: (...args: unknown[]) => mockSaveConversationPreviews(...args),
}));

function buildScreenProps() {
  return {
    navigation: {
      navigate: mockNavigate,
    } as never,
    route: {
      key: "Conversations-1",
      name: "Conversations",
      params: undefined,
    } as never,
  };
}

describe("ConversationsScreen", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockListConversations.mockResolvedValue({ conversations: [] });
    mockLoadConversationPreviews.mockResolvedValue([]);
    mockSaveConversationPreviews.mockResolvedValue(undefined);
  });

  it("navigates to organization usage from header action", async () => {
    render(<ConversationsScreen {...buildScreenProps()} />);

    await waitFor(() => {
      expect(mockListConversations).toHaveBeenCalledWith(40);
    });

    fireEvent.press(screen.getByText("Org"));
    expect(mockNavigate).toHaveBeenCalledWith("OrganizationUsage");
  });
});
