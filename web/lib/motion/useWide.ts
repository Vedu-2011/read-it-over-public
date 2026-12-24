"use client";
import { useEffect, useState } from "react";

const WIDE_QUERY = "(min-width: 1024px)";
/** Room for a scene that holds still while it plays: any screen but a phone on its side. Same query in home.css. */
export const PIN_QUERY = "(min-width: 1024px), (min-height: 500px)";

/** True while the query matches, and it updates when the window crosses it, so pinned scenes are rebuilt or removed. */
export function useWide(query = WIDE_QUERY): boolean {
  // read at first render on the client (only effects use it, so the server value never reaches the markup)
  const [wide, setWide] = useState(() => typeof window !== "undefined" && window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const update = () => setWide(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [query]);
  return wide;
}
