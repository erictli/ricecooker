import { useSyncExternalStore } from "react";

const QUERY = "(prefers-reduced-motion: reduce)";
/** The reader has asked for less motion. */
export function useStill() {
  return useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia(QUERY);
      query.addEventListener("change", changed);
      return () => query.removeEventListener("change", changed);
    },
    () => window.matchMedia(QUERY).matches,
    () => false,
  );
}
