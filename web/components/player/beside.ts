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

/** The first of these sizes (biggest first) that fits beside the math on one line without lying over another row of print,
 *  and where it goes. Null when none does: then the page stays readable, and the caption has the words in full.
 *  `print` = the boxes of everything printed on the page; what stands on the math's own line may be covered. */
export function clearBeside(math: Box, sizes: { width: number; height: number }[], print: Box[], view: View, gap: number): { size: number; place: Place } | null {
  const end = math.left + math.width;
  const bottom = math.top + math.height;
  const middle = math.top + math.height / 2;
  const otherRows = print.filter((b) => {
    const at = b.top + b.height / 2;
    return at < math.top || at > bottom;
  });
  for (const [size, { width, height }] of sizes.entries()) {
    const reach = (height / 2) * (1 - 2 * BRUSH);
    const near = otherRows.filter((b) => b.top < middle + reach && b.top + b.height > middle - reach);
    const free = (left: number) => left >= view.left && left + width <= view.right && !near.some((b) => b.left < left + width && b.left + b.width > left);
    if (free(end + gap)) return { size, place: { side: "right", x: end + gap, maxWidth: null } };
    if (free(math.left - gap - width)) return { size, place: { side: "left", x: math.left - gap, maxWidth: null } };
  }
  return null;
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
