import type Lenis from "lenis";

let current: Lenis | null = null;
export function setLenis(l: Lenis | null) {
  current = l;
}
/** The site's smooth scroller, if it is running (null before it loads, and with reduced motion). */
export function getLenis() {
  return current;
}
export function scrollToY(y: number, seconds: number) {
  if (current) current.scrollTo(y, { duration: seconds });
  else window.scrollTo({ top: y });
}
