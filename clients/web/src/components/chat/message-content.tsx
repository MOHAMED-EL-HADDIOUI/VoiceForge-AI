import { cn } from "@/lib/cn";

interface CodeBlockProps {
  code: string;
  language?: string;
  className?: string;
}

export function CodeBlock({ code, language, className }: CodeBlockProps): JSX.Element {
  const lines = code.split("\n");
  const showLineNumbers = lines.length > 3;

  return (
    <pre
      className={cn(
        "overflow-x-auto rounded-lg bg-zinc-900 p-4 text-sm text-zinc-100",
        className
      )}
    >
      {language && (
        <div className="mb-2 border-b border-zinc-700 pb-2 text-xs text-zinc-400">
          {language}
        </div>
      )}
      <code className={cn(showLineNumbers && "flex")}>
        {showLineNumbers ? (
          <div className="flex">
            <span className="mr-4 select-none text-zinc-600">
              {lines.map((_, i) => (
                <span key={i} className="block">
                  {String(i + 1).padStart(3, " ")}
                </span>
              ))}
            </span>
            <span className="flex-1">
              {lines.map((line, i) => (
                <span key={i} className="block">
                  {line || " "}
                </span>
              ))}
            </span>
          </div>
        ) : (
          code
        )}
      </code>
    </pre>
  );
}

interface MessageContentProps {
  content: string;
  className?: string;
}

export function MessageContent({ content, className }: MessageContentProps): JSX.Element {
  const codeBlockRegex = /```(\w*)\n?([\s\S]*?)```/g;
  const parts: JSX.Element[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = codeBlockRegex.exec(content)) !== null) {
    if (match.index > lastIndex) {
      parts.push(
        <span key={key++}>{content.slice(lastIndex, match.index)}</span>
      );
    }

    const language = match[1] || "text";
    const code = match[2].trim();

    parts.push(
      <CodeBlock key={key++} code={code} language={language} />
    );

    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < content.length) {
    parts.push(<span key={key++}>{content.slice(lastIndex)}</span>);
  }

  if (parts.length === 0) {
    parts.push(<span key={0}>{content}</span>);
  }

  return (
    <div className={cn("whitespace-pre-wrap break-words text-sm leading-6", className)}>
      {parts}
    </div>
  );
}
