import { useEffect } from "react";

export function useAutoScroll(element: HTMLElement | null, deps: ReadonlyArray<unknown>): void {
  useEffect(() => {
    if (!element) return;
    element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}
