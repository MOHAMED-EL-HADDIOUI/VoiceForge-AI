import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Sidebar } from "@/components/layout/sidebar";

describe("Sidebar", () => {
  afterEach(() => {
    cleanup();
  });

  function buildConversation(id: string, title: string) {
    const now = new Date().toISOString();
    return {
      id,
      title,
      createdAt: now,
      updatedAt: now,
      messages: [],
      visibleCount: 30,
    };
  }

  function renderSidebar(overrides?: Partial<ComponentProps<typeof Sidebar>>) {
    const onSearchChange = vi.fn();
    const onSelectConversation = vi.fn();
    const onCreateConversation = vi.fn();
    const onDeleteConversation = vi.fn();

    const renderResult = render(
      <Sidebar
        collapsed={false}
        search=""
        onSearchChange={onSearchChange}
        conversations={[buildConversation("c1", "First"), buildConversation("c2", "Second")]}
        activeConversationId={null}
        onSelectConversation={onSelectConversation}
        onCreateConversation={onCreateConversation}
        onDeleteConversation={onDeleteConversation}
        {...overrides}
      />,
    );

    return {
      ...renderResult,
      onSearchChange,
      onSelectConversation,
      onCreateConversation,
      onDeleteConversation,
    };
  }

  it("renders conversations and selects one", async () => {
    const user = userEvent.setup();
    const { onSelectConversation } = renderSidebar({
      conversations: [buildConversation("c1", "First")],
    });

    await user.click(screen.getByRole("button", { name: /open conversation first/i }));
    expect(onSelectConversation).toHaveBeenCalledWith("c1");
  });

  it("triggers create conversation action", async () => {
    const user = userEvent.setup();
    const { onCreateConversation } = renderSidebar();

    await user.click(screen.getByRole("button", { name: /initialize sequence/i }));

    expect(onCreateConversation).toHaveBeenCalledTimes(1);
  });

  it("updates search query", async () => {
    const user = userEvent.setup();
    const { onSearchChange } = renderSidebar();

    const input = screen.getByPlaceholderText("Search neural mesh...");
    await user.type(input, "neural");

    expect(onSearchChange).toHaveBeenCalled();
  });

  it("deletes conversation without selecting it", async () => {
    const user = userEvent.setup();
    const { onDeleteConversation, onSelectConversation } = renderSidebar({
      conversations: [buildConversation("c1", "First")],
    });

    await user.click(screen.getByRole("button", { name: "Delete First" }));

    expect(onDeleteConversation).toHaveBeenCalledWith("c1");
    expect(onSelectConversation).not.toHaveBeenCalled();
  });

  it("keeps inactive rows unselected on unrelated key presses", () => {
    const { onSelectConversation } = renderSidebar({
      conversations: [buildConversation("c1", "First")],
    });

    const row = screen.getByRole("button", { name: /open conversation first/i });
    fireEvent.keyDown(row, { key: "Escape" });

    expect(onSelectConversation).not.toHaveBeenCalled();
  });

  it("supports keyboard selection using Enter and Space", () => {
    const { onSelectConversation } = renderSidebar({
      conversations: [buildConversation("c1", "First")],
    });

    const row = screen.getByRole("button", { name: /open conversation first/i });
    fireEvent.keyDown(row, { key: "Enter" });
    fireEvent.keyDown(row, { key: " " });

    expect(onSelectConversation).toHaveBeenCalledTimes(2);
    expect(onSelectConversation).toHaveBeenNthCalledWith(1, "c1");
    expect(onSelectConversation).toHaveBeenNthCalledWith(2, "c1");
  });

  it("renders active row styles when conversation is selected", () => {
    renderSidebar({
      conversations: [buildConversation("c1", "First"), buildConversation("c2", "Second")],
      activeConversationId: "c1",
    });

    const deleteButton = screen.getByRole("button", { name: "Delete First" });
    expect(deleteButton.className).toContain("md:opacity-100");
  });

  it("filters conversations by search query", () => {
    renderSidebar({
      search: "sec",
      conversations: [buildConversation("c1", "First"), buildConversation("c2", "Second")],
    });

    expect(screen.queryByRole("button", { name: /open conversation first/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /open conversation second/i })).toBeInTheDocument();
  });

  it("renders empty state when search has no matches", () => {
    renderSidebar({
      search: "does-not-exist",
      conversations: [buildConversation("c1", "First")],
    });

    expect(screen.getByText("No nodes found")).toBeInTheDocument();
  });

  it("uses New Thread fallback labels when conversation title is empty", () => {
    renderSidebar({
      conversations: [buildConversation("c-empty", "")],
    });

    expect(screen.getByRole("button", { name: "Open conversation New Thread" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete" })).toBeInTheDocument();
  });

  it("handles empty titles while filtering", () => {
    renderSidebar({
      search: "fir",
      conversations: [buildConversation("c-empty", ""), buildConversation("c1", "First")],
    });

    expect(screen.queryByRole("button", { name: "Open conversation New Thread" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /open conversation first/i })).toBeInTheDocument();
  });

  it("focuses search field when focus event is dispatched", () => {
    renderSidebar();

    const input = screen.getByPlaceholderText("Search neural mesh...");
    expect(input).not.toHaveFocus();

    window.dispatchEvent(new CustomEvent("voiceforge-focus-search"));

    expect(input).toHaveFocus();
  });

  it("updates virtual list height on window resize", async () => {
    Object.defineProperty(window, "innerHeight", {
      configurable: true,
      writable: true,
      value: 700,
    });

    const { container } = renderSidebar({
      conversations: [buildConversation("c1", "First"), buildConversation("c2", "Second")],
    });

    const list = container.querySelector(".scrollbar-hide") as HTMLDivElement;
    expect(list.style.height).toBe("460px");

    Object.defineProperty(window, "innerHeight", {
      configurable: true,
      writable: true,
      value: 900,
    });
    window.dispatchEvent(new Event("resize"));

    await waitFor(() => {
      expect(list.style.height).toBe("660px");
    });
  });

  it("hides system status block when collapsed", () => {
    renderSidebar({ collapsed: true });

    expect(screen.queryByText("System Status")).not.toBeInTheDocument();
  });
});
