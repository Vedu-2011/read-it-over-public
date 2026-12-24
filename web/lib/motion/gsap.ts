/// <reference types="gsap" />
/** What is left of the motion helpers. The site moves in one place only, the rows of Question 16 on the home page, and
 *  that is plain CSS. The worksheet player still imports these names, so here they stand still. */
export const EASE = { rise: "none", out: "none" } as const;
export const INTRO_DONE_EVENT = "rio:intro-done";

export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** No page plays an intro. */
export const introAllowed = () => false;

interface Still {
  from(...args: unknown[]): Still;
  timeline(...args: unknown[]): Still;
  kill(): void;
}
/** Takes the player's calls and moves nothing: every element is simply in its place. */
const still: Still = { from: () => still, timeline: () => still, kill: () => {} };
export const setupGsap = () => still;
