import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Composer } from "@/components/chat/composer";

vi.mock("@/components/chat/voice-button", () => ({
  VoiceButton: ({
    disabled,
    onVoiceSubmit,
  }: {
    disabled: boolean;
    onVoiceSubmit: (payload: { transcript: string; blobKey?: string }) => void;
  }) => (
    <>
      <button
        type="button"
        disabled={disabled}
        aria-label="Mock voice submit"
        onClick={() => onVoiceSubmit({ transcript: "  Voice transcript  ", blobKey: "blob-1" })}
      >
        Mock voice submit
      </button>
      <button
        type="button"
        disabled={disabled}
        aria-label="Mock empty voice submit"
        onClick={() => onVoiceSubmit({ transcript: "   ", blobKey: "blob-empty" })}
      >
        Mock empty voice submit
      </button>
    </>
  ),
}));

describe("Composer", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("sends message on Enter and preserves Shift+Enter", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="hello" disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    const textbox = screen.getByLabelText("Message input");
    await user.click(textbox);
    await user.keyboard("{Enter}");
    expect(onSubmit).toHaveBeenCalledWith("hello");

    onSubmit.mockClear();
    await user.keyboard("{Shift>}{Enter}{/Shift}");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits sanitized input", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="<b>Hello</b>" disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(onSubmit).toHaveBeenCalledWith("Hello");
  });

  it("does not submit empty sanitized input", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="   " disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    const sendButton = screen.getByRole("button", { name: "Send message" });
    expect(sendButton).toBeDisabled();
    await user.click(sendButton);

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("does not submit when Enter is pressed on whitespace-only input", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="   " disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    const textbox = screen.getByLabelText("Message input");
    await user.click(textbox);
    await user.keyboard("{Enter}");

    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("calls onChange when textarea changes", () => {
    const onChange = vi.fn();
    render(<Composer value="" disabled={false} onChange={onChange} onSubmit={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("Message input"), { target: { value: "new prompt" } });
    expect(onChange).toHaveBeenCalledWith("new prompt");
  });

  it("submits sanitized voice transcript with blob key", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="" disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    await user.click(screen.getByRole("button", { name: "Mock voice submit" }));
    expect(onSubmit).toHaveBeenCalledWith("Voice transcript", "blob-1");
  });

  it("does not submit empty sanitized voice transcript", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();

    render(<Composer value="" disabled={false} onChange={vi.fn()} onSubmit={onSubmit} />);

    await user.click(screen.getByRole("button", { name: "Mock empty voice submit" }));
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("applies disabled state to form controls", () => {
    const { container } = render(
      <Composer value="hello" disabled onChange={vi.fn()} onSubmit={vi.fn()} />,
    );

    const form = container.querySelector("form") as HTMLFormElement;
    expect(form.className).toContain("opacity-60");
    expect(screen.getByLabelText("Message input")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Mock voice submit" })).toBeDisabled();
  });

  it("caps textarea auto-resize height at 200px", () => {
    const scrollHeightSpy = vi.spyOn(
      HTMLTextAreaElement.prototype,
      "scrollHeight",
      "get",
    );
    scrollHeightSpy.mockReturnValue(500);

    render(<Composer value="sized message" disabled={false} onChange={vi.fn()} onSubmit={vi.fn()} />);

    const textarea = screen.getByLabelText("Message input") as HTMLTextAreaElement;
    expect(textarea.style.height).toBe("200px");
  });
});
