"use client";
import { useEffect } from "react";
import { askForVoices } from "@/lib/voice";

/** Some browsers only load their voices once they are asked, so ask early: the first press then speaks at once. */
export function Voices() {
  useEffect(askForVoices, []);
  return null;
}

interface Glide {
  resize(): void;
  reset(): void;
  scrollTo(y: number, options?: { duration?: number; immediate?: boolean; force?: boolean }): void;
}
/** The site has no smooth-scroll library any more: the page scrolls the way the browser scrolls. The worksheet player
 *  still asks for one, and falls back to the browser when there is none. */
export const getLenis = (): Glide | null => null;
