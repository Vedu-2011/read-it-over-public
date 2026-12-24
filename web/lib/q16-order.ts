import shapes from "./q16-shapes.json";
import { FILE_SAYS, FIXED_SAYS } from "./hear";

/** Question 16's real printed marks (scripts/trace-marks.py), in the order the file stores them. Units: PDF points,
 *  origin at the page's top left. Paths are in hundredths of a point. */
export const UNIT = 100;
export const PAGE_W = shapes.page[0] / UNIT;
export const PAGE_H = shapes.page[1] / UNIT;

export type Box = readonly [number, number, number, number];
export interface OrderMark { id: string; text: string; box: Box; d: string; stem: boolean; group: number }

const toPt = (b: number[]): Box => [b[0] / UNIT, b[1] / UNIT, b[2] / UNIT, b[3] / UNIT];
/** Which of the five fractions a mark belongs to: 0 = 4/4, 1..4 = choices A to D, -1 = not math. */
const GROUP: Record<string, number> = { n4top: 0, n4bot: 0, A2: 1, A1: 1, B2: 2, B2b: 2, C4: 3, C1: 3, D4: 4, D2: 4 };

export const ORDER: OrderMark[] = shapes.marks.map((m) => ({ id: m.id, text: m.text, box: toPt(m.box), d: m.d, stem: /^w\d$/.test(m.id), group: GROUP[m.id] ?? -1 }));
export const BARS: Box[] = shapes.bars.map(toPt);

/** The words Read It Over writes for choices A to D, and the middle of each fraction bar on the page (points). */
export const CHOICES = ["two over one", "two halves", "four over one", "four halves"].map((words, i) => ({ words, x: 118, y: (BARS[i + 1][1] + BARS[i + 1][3]) / 2 }));

/** The question's own fraction: its words sit centred under it, because after the "?" they would read as an answer. */
export const ASKED = { words: "four fourths", x: (BARS[0][0] + BARS[0][2]) / 2, y: (BARS[0][1] + BARS[0][3]) / 2 + 26 };

export const FILE_WORDS = FILE_SAYS.split(" ");
const starts = (text: string) => [...text.matchAll(/\S+/g)].map((m) => m.index);
const FILE_STARTS = starts(FILE_SAYS);
/** The stored word being spoken at this character. */
export function fileWordAt(char: number): number {
  let k = 0;
  FILE_STARTS.forEach((s, i) => { if (char >= s) k = i; });
  return k;
}
const GROUP_STARTS = ["four fourths?", "A,", "B,", "C,", "D,"].map((s) => FIXED_SAYS.indexOf(s));
/** The fraction being spoken at this character of the fixed reading, or -1 while the voice is still on the stem. */
export function fixedGroupAt(char: number): number {
  let k = -1;
  GROUP_STARTS.forEach((s, i) => { if (char >= s) k = i; });
  return k;
}
