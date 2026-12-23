"use client";
import { useEffect, useState } from "react";

const WIDE_QUERY = "(min-width: 1024px)";

/** True on wide screens, and it updates when the window crosses 1024 px, so pinned scenes are rebuilt or removed. */
export function useWide(): boolean {
  // read at first render on the client (only effects use it, so the server value never reaches the markup)
  const [wide, setWide] = useState(() => typeof window !== "undefined" && window.matchMedia(WIDE_QUERY).matches);
  useEffect(() => {
    const mq = window.matchMedia(WIDE_QUERY);
    const update = () => setWide(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);
  return wide;
}
