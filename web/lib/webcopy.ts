import { safeMathml } from "./mathml";
import { ownText, type OwnedItem } from "./mathtext";
import { hasNoPlace } from "./readings";
import { byTurn, pageTurn, turnBox, turnItems, turnReadings, type Turn } from "./turn";
import type { Reading } from "./types";

export interface TextItem {
  str: string;
  x: number; // PDF points, origin bottom-left (same space as Reading.bbox)
  y: number;
  w: number;
  h: number;
  /** which way it runs, in quarter turns to the left; nothing = left to right */
  turn?: Turn;
}

export interface PageText {
  page: number;
  items: TextItem[];
}

const LINE_TOLERANCE = 0.6; // share of the text height two items can differ by and still be one line

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

type Piece = { kind: "text"; item: OwnedItem } | { kind: "math"; r: Reading; x: number; y: number; h: number; turn: Turn };

const lines = (pieces: Piece[]) => byTurn(pieces, (p) => (p.kind === "text" ? (p.item.turn ?? 0) : p.turn)).flatMap(([t, some]) => linesOf(some, t));

function linesOf(pieces: Piece[], turn: Turn): Piece[][] {
  const placed = new Map(pieces.map((p) => [p, p.kind === "text" ? turnItems([p.item], turn)[0] : p]));
  const yOf = (p: Piece) => placed.get(p)!.y + (p.kind === "text" ? p.item.h / 2 : 0);
  const hOf = (p: Piece) => (p.kind === "text" ? p.item.h || 10 : p.h);
  const xOf = (p: Piece) => placed.get(p)!.x;
  const sorted = [...pieces].sort((a, b) => yOf(b) - yOf(a));
  const out: { y: number; h: number; ps: Piece[] }[] = [];
  for (const p of sorted) {
    const line = out.find((l) => Math.abs(l.y - yOf(p)) <= Math.max(l.h, hOf(p)) * LINE_TOLERANCE);
    if (line) line.ps.push(p);
    else out.push({ y: yOf(p), h: hOf(p), ps: [p] });
  }
  return out.map((l) => l.ps.sort((a, b) => xOf(a) - xOf(b)));
}

/** where a piece goes in its line when nobody knows its place: after all the words of the line, which stay whole */
export const LINE_END = 1e6;

const notSure = (marks?: string[]) => `[Math I can't tell. A person needs to check it.${marks ? ` The file says: ${marks.join(" ")}` : ""}]`;

// Builds a stand-alone HTML page: the text of each page line by line, with each expression as MathML
// (or the confirmed words) where it sits. Expressions nobody confirmed keep the page's own marks and say so.
// `notes` = a plain sentence for each page that could not be read, so no page is ever empty without a word.
export function buildWebCopy(title: string, pages: PageText[], readings: Reading[], answers: Record<string, string>, notes: Record<number, string> = {}): string {
  const body: string[] = [];
  for (const pg of pages) {
    const turn = pageTurn(pg.items);
    const rs = turnReadings(readings.filter((r) => r.page === pg.page), turn);
    const own = new Map<string, string[]>();
    const way = new Map<string, Turn>(); // the way the letters of a piece of math run
    const pieces: Piece[] = [];
    for (const item of ownText(turnItems(pg.items, turn), rs)) {
      if (!item.str.trim()) continue;
      if (item.math) {
        own.set(item.math, [...(own.get(item.math) ?? []), item.str.trim()]);
        way.set(item.math, item.turn ?? 0);
      } else pieces.push({ kind: "text", item });
    }
    for (const r of rs) {
      const own = way.get(r.id) ?? 0;
      const [x0, y0, , y1] = turnBox(r.bbox, own);
      pieces.push({ kind: "math", r, x: x0 + (hasNoPlace(r) ? LINE_END : 0), y: (y0 + y1) / 2, h: Math.max(4, (y1 - y0) / 2), turn: own });
    }
    body.push(`<section aria-labelledby="p${pg.page}"><h2 id="p${pg.page}">Page ${pg.page}</h2>`);
    if (notes[pg.page]) body.push(`<p><strong>${esc(notes[pg.page])}</strong></p>`);
    for (const line of lines(pieces)) {
      const html = line
        .map((p, i) => {
          if (p.kind === "text") return (p.item.glued && line[i - 1]?.kind === "math" ? "" : " ") + esc(p.item.str);
          const answer = answers[p.r.id];
          if (p.r.status !== "ok" && !answer) return ` <mark>${esc(notSure(own.get(p.r.id)))}</mark>`;
          const mml = answer ? null : safeMathml(p.r.mathml);
          return " " + (mml ?? `<span role="math" aria-label="${esc(answer || p.r.speech || "")}">${esc(answer || p.r.speech || "")}</span>`);
        })
        .join("")
        .replace(/\s+/g, " ")
        .trim();
      if (html) body.push(`<p>${html}</p>`);
    }
    body.push(`</section>`);
  }
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} (web copy)</title>
<style>body{font:1.15rem/1.6 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#15171c;background:#fff}math{font-size:1.2em}h1{overflow-wrap:anywhere}h2{margin-top:2.5rem}</style>
</head>
<body>
<main>
<h1>${esc(title)}</h1>
<p>Web copy made by Read It Over. Math is written as MathML, a format made to hold math. I have not tested it with a screen reader. Pictures and layout are not included.</p>
${body.join("\n")}
</main>
</body>
</html>
`;
}
