// Spots on a page that hold math or words with no letters stored in the file: drawn as shapes, or a small picture.
// web/public/py/unread.py finds them. The reader can't read them, so the page says how many there are and where.
import type { PageFacts } from "@/lib/engine-client";
import { fromPdf, overDrawing, tidySpot, type Added, type Spot } from "./add";
import type { PageInfo } from "./pages";
import { pageList } from "./reading";

export type Unread = PageFacts["unread"][number];

/** Room around a spot, so the box takes in all of it (PDF points). */
const PAD_PT = 3;

/** A list of more pages than this is no help: the map and the line over each page show which. */
const NAMED = 8;

const spots = (n: number) => `${n.toLocaleString("en-US")} ${n === 1 ? "spot" : "spots"}`;

/** What they are instead of typed letters. */
function made(all: Unread[]): string {
  const drawn = all.some((u) => u.kind === "drawn");
  const picture = all.some((u) => u.kind === "picture");
  if (all.length === 1) return drawn ? "It is drawn, not typed." : "It is a picture, not typed.";
  return drawn && picture ? "They are drawn or pictures, not typed." : drawn ? "They are drawn, not typed." : "They are pictures, not typed.";
}

/** The one line over a page. */
export const unreadLine = (all: Unread[]) => `I can’t read ${spots(all.length)} on this page. ${made(all)}`;

/** The same for a whole file, on the finish. */
export function unreadNote(pages: { page: number; spots: number }[]): string {
  const n = pages.reduce((sum, p) => sum + p.spots, 0);
  const [it, has] = n === 1 ? ["it", "it has"] : ["them", "they have"];
  const where = pages.length > NAMED ? `${pages.length} pages` : pageList(pages.map((p) => p.page));
  return `${where} ${pages.length === 1 ? "has" : "have"} ${spots(n)} I can’t read. Until you add ${it}, ${has} no words in the fixed PDF or the web copy.`;
}

/** The spots nobody has put into words yet. */
export const stillUnread = (all: Unread[], added: Added[]): Unread[] =>
  all.filter((u) => !added.some((a) => overDrawing(a, u.bbox) || overDrawing({ ...a, bbox: a.box }, u.bbox)));

/** A spot as a box on the drawn page, on turned pages too. */
export const spotOf = (info: PageInfo, [x0, y0, x1, y1]: Unread["bbox"]): Spot =>
  tidySpot(info, fromPdf(info, [x0 - PAD_PT, y0 - PAD_PT, x1 + PAD_PT, y1 + PAD_PT]));

/** The spots in the order they are read on the page as it is seen: rows from the top, each from the left. */
export function inOrder(info: PageInfo, all: Unread[]): Spot[] {
  const boxes = all.map((u) => spotOf(info, u.bbox)).sort((a, b) => a[1] - b[1] || a[0] - b[0]);
  const rows: Spot[][] = [];
  for (const b of boxes) {
    const row = rows.find(([first]) => (b[1] + b[3]) / 2 < first[3]);
    if (row) row.push(b);
    else rows.push([b]);
  }
  return rows.flatMap((r) => r.sort((a, b) => a[0] - b[0]));
}
