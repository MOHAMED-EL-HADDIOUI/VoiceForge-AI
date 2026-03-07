import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { MessageContent } from "@/components/chat/message-content";

describe("MessageContent", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders plain text content", () => {
    render(<MessageContent content="Hello VoiceForge" />);

    expect(screen.getByText("Hello VoiceForge")).toBeInTheDocument();
  });

  it("renders a single code block with language and line numbers for long snippets", () => {
    const { container } = render(
      <MessageContent
        content={"```ts\nconst a = 1;\nconst b = 2;\nconst c = 3;\nconsole.log(a + b + c);\n```"}
      />,
    );

    expect(screen.getByText("ts")).toBeInTheDocument();
    const lineNumberGutter = container.querySelector("span.text-zinc-600");
    expect(lineNumberGutter).toBeInTheDocument();
    expect(lineNumberGutter?.textContent).toContain("1");
    expect(lineNumberGutter?.textContent).toContain("4");
    expect(screen.getByText("const a = 1;")).toBeInTheDocument();
    expect(screen.getByText("console.log(a + b + c);")).toBeInTheDocument();
  });

  it("renders text before and after code block", () => {
    render(<MessageContent content={"Before\n```py\nprint('hi')\n```\nAfter"} />);

    expect(screen.getByText("Before")).toBeInTheDocument();
    expect(screen.getByText("py")).toBeInTheDocument();
    expect(screen.getByText("print('hi')")).toBeInTheDocument();
    expect(screen.getByText("After")).toBeInTheDocument();
  });

  it("falls back to text language label when code fence has no language", () => {
    render(<MessageContent content={"```\nline one\nline two\n```"} />);

    expect(screen.getByText("text")).toBeInTheDocument();
  });

  it("renders short code blocks without line number gutter", () => {
    const { container } = render(<MessageContent content={"```js\nconst n = 1;\nconst m = 2;\n```"} />);

    expect(screen.getByText("js")).toBeInTheDocument();
    expect(container.querySelector("code")).toHaveTextContent("const n = 1;");
    expect(container.querySelector("code")).toHaveTextContent("const m = 2;");
    expect(container.querySelector("span.text-zinc-600")).not.toBeInTheDocument();
  });

  it("renders blank lines inside numbered code blocks", () => {
    const { container } = render(
      <MessageContent content={"```ts\nconst a = 1;\n\nconst c = 3;\nconst d = 4;\n```"} />,
    );

    const blocks = container.querySelectorAll("code span.flex-1 span.block");
    expect(blocks).toHaveLength(4);
    expect(blocks[1].textContent).toBe(" ");
  });

  it("renders empty content without throwing", () => {
    const { container } = render(<MessageContent content="" />);

    expect(container.querySelector("div")).toBeInTheDocument();
    expect(container.textContent).toBe("");
  });
});
