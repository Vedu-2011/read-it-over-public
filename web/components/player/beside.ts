// Where the words beside a piece of math go, so they stay whole inside the part of the page on show.
// Everything here is in % of the drawn sheet (the full page), the same units as boxOf().
import type { Box, Camera } from "./pages";

/** The part of the sheet a person can see, left to right, in % of the sheet. */
export interface View {
  left: number;
  right: number;
}

/** right / left = beside the math on that side; below = under it, when neither side has room. */
export type Side = "right" | "left" | "below";

export interface Place {
  side: Side;
  /** % of the sheet from its left edge: where the words start (right, below) or end (left) */
  x: number;
  /** % of the sheet width the words may take before they wrap; null = they fit on one line */
  maxWidth: number | null;
}

const FULL: Box = { left: 0, top: 0, width: 100, height: 100 };
/** A little paper between the words and the frame edge, in % of the frame. */
const EDGE_PCT = 1.2;
/** Less room than this share of the words' own width on both sides: wrapping would make a thin tower, so they go under. */
const MIN_SHARE = 0.55;

/** What the frame shows of the sheet: the crop, and inside it what the page camera has zoomed to. */
export function viewOf(crop: Box | null, cam: Camera): View {
  const c = crop ?? FULL;
  const x0 = -cam.x / cam.s;
  const x1 = (100 - cam.x) / cam.s;
  const edge = EDGE_PCT / cam.s;
  return { left: c.left + ((x0 + edge) * c.width) / 100, right: c.left + ((x1 - edge) * c.width) / 100 };
}

/** Right of the math if the words fit there, else left of it, else whichever side has more room (wrapping), else under it. */
export function besideMath(math: Box, width: number, view: View, gap: number): Place {
  const end = math.left + math.width;
  const roomRight = view.right - end - gap;
  const roomLeft = math.left - gap - view.left;
  if (width <= roomRight) return { side: "right", x: end + gap, maxWidth: null };
  if (width <= roomLeft) return { side: "left", x: math.left - gap, maxWidth: null };
  const room = Math.max(roomRight, roomLeft);
  if (room >= width * MIN_SHARE) {
    return roomRight >= roomLeft ? { side: "right", x: end + gap, maxWidth: roomRight } : { side: "left", x: math.left - gap, maxWidth: roomLeft };
  }
  const span = view.right - view.left;
  const x = Math.max(view.left, Math.min(math.left, view.right - width));
  return { side: "below", x, maxWidth: width > span ? span : null };
}

/** The CSS for a Place: left or right edge, the line it sits on, and the width it may take. */
export function placeStyle(p: Place, math: Box): React.CSSProperties {
  const top = p.side === "below" ? `${math.top + math.height}%` : `${math.top + math.height / 2}%`;
  const width = p.maxWidth == null ? {} : { maxWidth: `${p.maxWidth}%`, whiteSpace: "normal" as const };
  if (p.side === "left") return { right: `${100 - p.x}%`, top, ...width };
  return { left: `${p.x}%`, top, ...width };
}

let ruler: CanvasRenderingContext2D | null | undefined;
const family = () => (typeof document === "undefined" ? "sans-serif" : getComputedStyle(document.body).fontFamily || "sans-serif");

/** How wide a line of words is, in px, at a weight and size. Falls back to a fair guess where there is no canvas. */
export function textPx(text: string, px: number, weight = 600, tracking = 0): number {
  if (ruler === undefined) ruler = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
  const guess = text.length * px * 0.56;
  if (!ruler) return guess + text.length * tracking * px;
  ruler.font = `${weight} ${px}px ${family()}`;
  const w = ruler.measureText(text).width;
  return (w > 0 ? w : guess) + text.length * tracking * px;
}
