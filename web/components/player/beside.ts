// Where the words beside a piece of math go, so they stay whole inside the part of the page on show.
// Everything here is in % of the drawn sheet (the full page), the same units as boxOf().
import type { Box, Camera } from "./pages";

/** The part of the sheet a person can see, in % of the sheet (left/right of its width, top/bottom of its height). */
export interface View {
  left: number;
  right: number;
  top?: number;
  bottom?: number;
}

/** right / left = beside the math on that side; below = under it, when neither side has room; above = over it, when
 *  under it would run past the bottom of the frame. */
export type Side = "right" | "left" | "below" | "above";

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
  const y0 = -cam.y / cam.s;
  const y1 = (100 - cam.y) / cam.s;
  const edge = EDGE_PCT / cam.s;
  return {
    left: c.left + ((x0 + edge) * c.width) / 100,
    right: c.left + ((x1 - edge) * c.width) / 100,
    top: c.top + ((y0 + edge) * c.height) / 100,
    bottom: c.top + ((y1 - edge) * c.height) / 100,
  };
}

/** Right of the math if the words fit there, else left of it, else whichever side has more room (wrapping), else under
 *  it, or over it when under it would run past the bottom. `height` is the words' height in % of the sheet height. */
export function besideMath(math: Box, width: number, view: View, gap: number, height = 0): Place {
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
  const maxWidth = width > span ? span : null;
  const lines = maxWidth ? Math.ceil(width / span) : 1;
  const under = math.top + math.height + height * lines <= (view.bottom ?? 100);
  const over = math.top - height * lines >= (view.top ?? 0);
  return { side: !under && over ? "above" : "below", x, maxWidth };
}

/** Only this much of the words' height may brush a row above or below, so type set close together is not called covered. */
const BRUSH = 0.12;

/** The math's own marks may stick out of its box by this much, in % of the sheet width. */
const OWN_MARK_PCT = 0.5;

/** Words hung over or under the math leave this share of their height free between the two (0.3em in player.css). */
const HANG = 0.25;

/** The first of these sizes (biggest first) that fits on one line near the math without lying over any print, and where it
 *  goes: right of the math, left of it, over it, or under it. Null when nowhere is free: then the page stays readable, and
 *  the caption has the words in full. `print` = the boxes of everything printed on the page, the math's own marks too. */
export function clearBeside(math: Box, sizes: { width: number; height: number }[], print: Box[], view: View, gap: number): { size: number; place: Place } | null {
  const end = math.left + math.width;
  const bottom = math.top + math.height;
  const middle = math.top + math.height / 2;
  // print on the math's own line counts only where it runs past the math: a PDF often stores a whole line as one piece
  const others = print.flatMap((b) => {
    const y = b.top + b.height / 2;
    const right = b.left + b.width;
    if (y < math.top || y > bottom || right <= math.left || b.left >= end) return [b];
    return [
      { ...b, width: math.left - b.left },
      { ...b, left: end, width: right - end },
    ].filter((part) => part.width > OWN_MARK_PCT);
  });
  // words for math in view stay whole in it from top to bottom too; math outside it is measured again when the camera gets there
  // (its middle decides: the last row's box may touch the frame edge and still be on show)
  const inView = middle >= (view.top ?? 0) && middle <= (view.bottom ?? 100);
  const free = (left: number, top: number, width: number, height: number) => {
    const brush = height * BRUSH;
    return (
      left >= view.left &&
      left + width <= view.right &&
      (!inView || (top >= (view.top ?? 0) && top + height <= (view.bottom ?? 100))) &&
      !others.some((b) => b.left < left + width && b.left + b.width > left && b.top < top + height - brush && b.top + b.height > top + brush)
    );
  };
  // beside the math at any size comes before hanging over or under it
  for (const [size, { width, height }] of sizes.entries()) {
    const top = middle - height / 2;
    // the gap is free too: words past a "?" would look like they belong to something else
    if (free(end, top, width + gap, height)) return { size, place: { side: "right", x: end + gap, maxWidth: null } };
    if (free(math.left - gap - width, top, width + gap, height)) return { size, place: { side: "left", x: math.left - gap, maxWidth: null } };
  }
  for (const [size, { width, height }] of sizes.entries()) {
    // they end where the math ends: the camera keeps the left side of a line in view, so there they are never cut while it moves
    const x = Math.max(view.left, Math.min(end - width, view.right - width));
    const hung = height * (1 + HANG);
    if (math.top - hung >= (view.top ?? 0) && free(x, math.top - hung, width, height)) return { size, place: { side: "above", x, maxWidth: null } };
    if (bottom + hung <= (view.bottom ?? 100) && free(x, bottom + height * HANG, width, height)) return { size, place: { side: "below", x, maxWidth: null } };
  }
  return null;
}

/** The box one line of words takes up at a Place. */
export function wordsBox(p: Place, math: Box, width: number, height: number): Box {
  const left = p.side === "left" ? p.x - width : p.x;
  if (p.side === "above") return { left, top: math.top - height * (1 + HANG), width, height };
  if (p.side === "below") return { left, top: math.top + math.height + height * HANG, width, height };
  return { left, top: math.top + math.height / 2 - height / 2, width, height };
}

/** The CSS for a Place: left or right edge, the line it sits on, and the width it may take. */
export function placeStyle(p: Place, math: Box): React.CSSProperties {
  const top = p.side === "below" ? `${math.top + math.height}%` : p.side === "above" ? `${math.top}%` : `${math.top + math.height / 2}%`;
  // a long piece with no spaces (x2+3x−4=0) may break too, so wrapped words never run past the frame
  const width = p.maxWidth == null ? {} : { maxWidth: `${p.maxWidth}%`, whiteSpace: "normal" as const, overflowWrap: "anywhere" as const };
  if (p.side === "left") return { right: `${100 - p.x}%`, top, ...width };
  return { left: `${p.x}%`, top, ...width };
}

let ruler: CanvasRenderingContext2D | null | undefined;
let fontName: string | undefined;
/** The page's font, looked up once (not on every word). */
const family = () => {
  if (typeof document === "undefined") return "sans-serif";
  fontName ??= getComputedStyle(document.body).fontFamily || "sans-serif";
  return fontName;
};

/** How wide a line of words is, in px, at a weight and size. Falls back to a fair guess where there is no canvas. */
export function textPx(text: string, px: number, weight = 600, tracking = 0): number {
  if (ruler === undefined) ruler = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
  const guess = text.length * px * 0.56;
  if (!ruler) return guess + text.length * tracking * px;
  ruler.font = `${weight} ${px}px ${family()}`;
  const w = ruler.measureText(text).width;
  return (w > 0 ? w : guess) + text.length * tracking * px;
}
