export function TypingIndicator(): JSX.Element {
  return (
    <div
      className="inline-flex items-center gap-1 rounded-full bg-zinc-200 px-3 py-1 text-xs text-zinc-700 dark:bg-zinc-700/60 dark:text-zinc-300"
      aria-label="AI is typing"
    >
      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-zinc-600 dark:bg-zinc-300" />
      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-zinc-600 [animation-delay:120ms] dark:bg-zinc-300" />
      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-zinc-600 [animation-delay:240ms] dark:bg-zinc-300" />
    </div>
  );
}
