import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import toast from "react-hot-toast";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MessageBubble } from "@/components/chat/message-bubble";
import { useTextToSpeech } from "@/services/audio/tts";
import type { Message } from "@/types/chat";

vi.mock("react-hot-toast", () => ({
  default: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

vi.mock("@/services/audio/tts", () => ({
  useTextToSpeech: vi.fn(),
}));

function buildMessage(overrides?: Partial<Message>): Message {
  return {
    id: "msg-1",
    role: "assistant",
    content: "hello",
    createdAt: new Date().toISOString(),
    ...overrides,
  };
}

describe("MessageBubble", () => {
  let writeTextMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.clearAllMocks();
    const clipboard = (navigator.clipboard ?? {
      writeText: async (_text: string) => undefined,
    }) as { writeText: (text: string) => Promise<void> };
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: clipboard,
    });
    writeTextMock = vi.spyOn(clipboard, "writeText").mockResolvedValue(undefined) as unknown as ReturnType<
      typeof vi.fn
    >;
    vi.mocked(useTextToSpeech).mockReturnValue({
      isPlaying: false,
      play: vi.fn(),
      pause: vi.fn(),
      resume: vi.fn(),
      stop: vi.fn(),
    });
  });

  afterEach(() => {
    cleanup();
  });

  it("renders user message and supports edit", async () => {
    const onEditMessage = vi.fn();
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "user-1",
          role: "user",
          content: "hello",
        })}
        onEditMessage={onEditMessage}
        onRegenerateMessage={vi.fn()}
      />,
    );

    expect(screen.getByText("hello")).toBeInTheDocument();

    await user.click(screen.getAllByLabelText("Edit message")[0]);
    const editInput = screen.getByRole("textbox", { name: "Edit message" });
    await user.clear(editInput);
    await user.type(editInput, "updated");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onEditMessage).toHaveBeenCalledWith("user-1", "updated");
  });

  it("shows validation error when edited message is empty", async () => {
    const onEditMessage = vi.fn();
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "user-2",
          role: "user",
          content: "original",
        })}
        onEditMessage={onEditMessage}
        onRegenerateMessage={vi.fn()}
      />,
    );

    await user.click(screen.getAllByLabelText("Edit message")[0]);
    const editInput = screen.getByRole("textbox", { name: "Edit message" });
    await user.clear(editInput);
    await user.type(editInput, "   ");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(onEditMessage).not.toHaveBeenCalled();
    expect(toast.error).toHaveBeenCalledWith("Message cannot be empty");
  });

  it("cancels edit mode without saving changes", async () => {
    const onEditMessage = vi.fn();
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "user-cancel",
          role: "user",
          content: "keep me",
        })}
        onEditMessage={onEditMessage}
        onRegenerateMessage={vi.fn()}
      />,
    );

    await user.click(screen.getAllByLabelText("Edit message")[0]);
    expect(screen.getByRole("textbox", { name: "Edit message" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onEditMessage).not.toHaveBeenCalled();
    expect(screen.queryByRole("textbox", { name: "Edit message" })).not.toBeInTheDocument();
    expect(screen.getByText("keep me")).toBeInTheDocument();
  });

  it("supports copy, regenerate, and tts play actions for assistant messages", async () => {
    const onRegenerateMessage = vi.fn();
    const tts = {
      isPlaying: false,
      play: vi.fn(),
      pause: vi.fn(),
      resume: vi.fn(),
      stop: vi.fn(),
    };
    vi.mocked(useTextToSpeech).mockReturnValue(tts);
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "assistant-1",
          role: "assistant",
          content: "Assistant response",
          modelId: "model-x",
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={onRegenerateMessage}
      />,
    );

    expect(screen.getByText("Verified")).toBeInTheDocument();
    const copyButton = screen.getByRole("button", { name: "Copy message" });
    const regenerateButton = screen.getByRole("button", { name: "Regenerate response" });
    const ttsButton = screen.getByRole("button", { name: "Play speech" });

    await user.click(copyButton);
    expect(writeTextMock).toHaveBeenCalledWith("Assistant response");
    expect(toast.success).toHaveBeenCalledWith("Identity segment copied");

    await user.click(regenerateButton);
    expect(onRegenerateMessage).toHaveBeenCalledWith("assistant-1");

    await user.click(ttsButton);
    expect(tts.play).toHaveBeenCalledWith("Assistant response");
    expect(tts.pause).not.toHaveBeenCalled();
  });

  it("skips clipboard write when assistant message content is empty", async () => {
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "assistant-empty",
          role: "assistant",
          content: "",
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Copy message" }));

    expect(writeTextMock).not.toHaveBeenCalled();
    expect(toast.success).not.toHaveBeenCalledWith("Identity segment copied");
  });

  it("pauses tts when message audio is already playing", async () => {
    const tts = {
      isPlaying: true,
      play: vi.fn(),
      pause: vi.fn(),
      resume: vi.fn(),
      stop: vi.fn(),
    };
    vi.mocked(useTextToSpeech).mockReturnValue(tts);
    const user = userEvent.setup();

    render(
      <MessageBubble
        message={buildMessage({
          id: "assistant-2",
          role: "assistant",
          content: "Playing",
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={vi.fn()}
      />,
    );

    const ttsButton = screen.getByRole("button", { name: "Pause speech" });
    await user.click(ttsButton);

    expect(tts.pause).toHaveBeenCalledTimes(1);
    expect(tts.play).not.toHaveBeenCalled();
  });

  it("supports deleting user messages when confirmed", async () => {
    const onDeleteMessage = vi.fn();
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(true);

    render(
      <MessageBubble
        message={buildMessage({
          id: "user-3",
          role: "user",
          content: "delete me",
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={vi.fn()}
        onDeleteMessage={onDeleteMessage}
      />,
    );

    const deleteButton = screen.getByRole("button", { name: "Delete message" });
    await user.click(deleteButton);

    expect(confirmSpy).toHaveBeenCalledWith("Delete this message?");
    expect(onDeleteMessage).toHaveBeenCalledWith("user-3");
  });

  it("does not delete user message when confirmation is cancelled", async () => {
    const onDeleteMessage = vi.fn();
    const user = userEvent.setup();
    const confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(false);

    render(
      <MessageBubble
        message={buildMessage({
          id: "user-4",
          role: "user",
          content: "do not delete",
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={vi.fn()}
        onDeleteMessage={onDeleteMessage}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Delete message" }));

    expect(confirmSpy).toHaveBeenCalledWith("Delete this message?");
    expect(onDeleteMessage).not.toHaveBeenCalled();
  });

  it("shows assistant streaming state badge", () => {
    render(
      <MessageBubble
        message={buildMessage({
          id: "assistant-3",
          role: "assistant",
          content: "streaming",
          streaming: true,
        })}
        onEditMessage={vi.fn()}
        onRegenerateMessage={vi.fn()}
      />,
    );

    expect(screen.getByText("Neural Stream Active")).toBeInTheDocument();
  });
});
