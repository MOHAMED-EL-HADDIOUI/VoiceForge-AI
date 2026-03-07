import { cn } from "@/lib/cn";

export function Skeleton({ className }: { className?: string }): JSX.Element {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-zinc-300/80 dark:bg-zinc-800/80", className)}
      aria-hidden="true"
    />
  );
}
