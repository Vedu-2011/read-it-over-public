// Walking inside one expression by keyboard: Enter goes in, arrows move between parts, Escape comes out.
// Each part is announced with its role first ("top: four"), so it makes sense with eyes closed.
import type { Reading } from "@/lib/types";
import type { Rect } from "./script";

export interface MathNode {
  t: string;
  v?: string;
  g?: number[];
  c?: MathNode[] | MathNode;
  n?: MathNode;
  d?: MathNode;
  b?: MathNode;
  e?: MathNode;
  s?: MathNode;
  i?: MathNode | null;
  w?: MathNode;
  f?: MathNode;
  bar?: number[];
}

export interface Part {
  label: string;
  node: MathNode;
}

const ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
  "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
const TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];
const ORD: Record<number, [string, string]> = {
  2: ["half", "halves"], 3: ["third", "thirds"], 4: ["fourth", "fourths"], 5: ["fifth", "fifths"], 6: ["sixth", "sixths"],
  7: ["seventh", "sevenths"], 8: ["eighth", "eighths"], 9: ["ninth", "ninths"], 10: ["tenth", "tenths"],
  11: ["eleventh", "elevenths"], 12: ["twelfth", "twelfths"], 13: ["thirteenth", "thirteenths"],
  14: ["fourteenth", "fourteenths"], 15: ["fifteenth", "fifteenths"], 16: ["sixteenth", "sixteenths"],
  17: ["seventeenth", "seventeenths"], 18: ["eighteenth", "eighteenths"], 19: ["nineteenth", "nineteenths"],
  20: ["twentieth", "twentieths"], 100: ["hundredth", "hundredths"],
};
const OPS: Record<string, string> = {
  "+": "plus", "-": "minus", "−": "minus", "–": "minus", "×": "times", "·": "times", "*": "times", "÷": "divided by",
  "/": "divided by", "=": "equals", "<": "is less than", ">": "is greater than", "≤": "is less than or equal to",
  "≥": "is greater than or equal to", "≠": "is not equal to", "(": "open parenthesis", ")": "close parenthesis",
  "[": "open bracket", "]": "close bracket", ",": "comma", "%": "percent", "|": "absolute value", "π": "pi", "!": "factorial",
  ":": "to", "°": "degrees", "?": "question mark",
  "$": "dollar sign",
};
// Units printed short, said the way the engine says them (engine/tree.py UNIT_WORDS): one, more than one.
const UNITS: Record<string, [string, string]> = {
  m: ["meter", "meters"], cm: ["centimeter", "centimeters"], mm: ["millimeter", "millimeters"], km: ["kilometer", "kilometers"],
  kg: ["kilogram", "kilograms"], mg: ["milligram", "milligrams"], ml: ["milliliter", "milliliters"], ft: ["foot", "feet"],
  yd: ["yard", "yards"], mi: ["mile", "miles"], lb: ["pound", "pounds"], oz: ["ounce", "ounces"], hr: ["hour", "hours"],
};

/** "cm" → "centimeters", "km/hr" → "kilometers per hour". Any other text is said as written. */
function sayText(v: string, one = false): string {
  const [top, bottom, more] = v.toLowerCase().split("/");
  if (more !== undefined || !UNITS[top]) return v;
  const said = UNITS[top][one ? 0 : 1];
  if (bottom === undefined) return said;
  return bottom ? `${said} per ${UNITS[bottom]?.[0] ?? bottom}` : v;
}

/** The parts of a row in one breath: "$339" is "three hundred thirty nine dollars", "1 cm" is "one centimeter". */
function sayRow(kids: MathNode[], style: "teacher" | "over"): string {
  const out: string[] = [];
  for (let k = 0; k < kids.length; k++) {
    const [node, next] = [kids[k], kids[k + 1]];
    const before = kids[k - 1];
    if (node.t === "op" && node.v === "$" && (next?.t === "num" || next?.t === "mixed") && (!kids[k + 2] || kids[k + 2].t === "op") && (!before || before.t === "op")) {
      out.push(sayNode(next, style), next.v === "1" ? "dollar" : "dollars");
      k++;
    } else if (node.t === "text" && before?.t === "num") out.push(sayText(node.v ?? "", before.v === "1"));
    else out.push(sayNode(node, style));
  }
  return out.filter(Boolean).join(" ");
}

function under1000(n: number): string {
  const out: string[] = [];
  if (n >= 100) {
    out.push(ONES[Math.floor(n / 100)], "hundred");
    n %= 100;
  }
  if (n >= 20) {
    out.push(TENS[Math.floor(n / 10)] + (n % 10 ? " " + ONES[n % 10] : ""));
  } else if (n > 0 || !out.length) out.push(ONES[n]);
  return out.join(" ");
}

/** "1,250" → "one thousand two hundred fifty", "3.5" → "three point five". Anything else is said as written. */
export function numberWords(raw: string): string {
  const s = raw.replace(/,/g, "");
  if (!/^\d+(\.\d+)?$/.test(s)) return raw;
  const [whole, frac] = s.split(".");
  let n = Number(whole);
  let words: string;
  if (!Number.isSafeInteger(n) || n >= 1e12) words = whole.split("").map((d) => ONES[+d]).join(" ");
  else {
    const parts: string[] = [];
    for (const [size, name] of [[1e9, "billion"], [1e6, "million"], [1e3, "thousand"]] as const) {
      if (n >= size) {
        parts.push(under1000(Math.floor(n / size)), name);
        n %= size;
      }
    }
    if (n > 0 || !parts.length) parts.push(under1000(n));
    words = parts.join(" ");
  }
  if (frac) words += " point " + frac.split("").map((d) => ONES[+d]).join(" ");
  return words;
}

function isWhole(n?: MathNode): n is MathNode & { v: string } {
  return !!n && n.t === "num" && !!n.v && /^\d+$/.test(n.v);
}

/** Says one part of an expression. Fractions follow the app's spoken style (docs/CONTRACTS.md). */
export function sayNode(node: MathNode | null | undefined, style: "teacher" | "over" = "teacher"): string {
  if (!node) return "";
  switch (node.t) {
    case "num":
      return numberWords(node.v ?? "");
    case "op":
      return OPS[node.v ?? ""] ?? node.v ?? "";
    case "id":
      return node.v ?? "";
    case "text":
      return sayText(node.v ?? "");
    case "row":
      return sayRow(Array.isArray(node.c) ? node.c : [], style);
    case "frac": {
      if (style === "teacher" && isWhole(node.n) && isWhole(node.d)) {
        const top = Number(node.n.v);
        const ord = ORD[Number(node.d.v)];
        if (ord) return `${numberWords(node.n.v)} ${top === 1 ? ord[0] : ord[1]}`;
      }
      return `${sayNode(node.n, style)} over ${sayNode(node.d, style)}`;
    }
    case "sup": {
      const e = sayNode(node.e, style);
      if (e === "two") return `${sayNode(node.b, style)} squared`;
      if (e === "three") return `${sayNode(node.b, style)} cubed`;
      return `${sayNode(node.b, style)} to the power of ${e}`;
    }
    case "sub":
      return `${sayNode(node.b, style)} sub ${sayNode(node.s, style)}`;
    case "root": {
      const inner = sayNode(node.c as MathNode, style);
      if (node.i) return `root ${sayNode(node.i, style)} of ${inner}`;
      return `square root of ${inner}`;
    }
    case "mixed":
      return `${sayNode(node.w, style)} and ${sayNode(node.f, style)}`;
    default:
      return node.v ?? "";
  }
}

/** The named parts inside a node, in the order the arrows move through them. Leaves have none. */
export function partsOf(node: MathNode | null | undefined): Part[] {
  if (!node) return [];
  switch (node.t) {
    case "frac":
      return [
        { label: "top", node: node.n! },
        { label: "bottom", node: node.d! },
      ].filter((p) => p.node);
    case "sup":
      return [
        { label: "base", node: node.b! },
        { label: "power", node: node.e! },
      ].filter((p) => p.node);
    case "sub":
      return [
        { label: "base", node: node.b! },
        { label: "small number below", node: node.s! },
      ].filter((p) => p.node);
    case "root":
      return [
        { label: "inside the root", node: node.c as MathNode },
        ...(node.i ? [{ label: "root index", node: node.i }] : []),
      ].filter((p) => p.node);
    case "mixed":
      return [
        { label: "whole number", node: node.w! },
        { label: "fraction", node: node.f! },
      ].filter((p) => p.node);
    case "row": {
      const kids = Array.isArray(node.c) ? node.c : [];
      return kids.map((c, k) => ({ label: `part ${k + 1} of ${kids.length}`, node: c }));
    }
    default:
      return [];
  }
}

export function kindOf(node: MathNode | null | undefined): string {
  switch (node?.t) {
    case "frac":
      return "fraction";
    case "sup":
      return "power";
    case "sub":
      return "number with a small number below";
    case "root":
      return "root";
    case "mixed":
      return "mixed number";
    default:
      return "expression";
  }
}

/** Follows a path of part indexes down from the root. */
export function nodeAt(root: MathNode, path: number[]): MathNode | null {
  let n: MathNode | null = root;
  for (const k of path) {
    n = partsOf(n)[k]?.node ?? null;
    if (!n) return null;
  }
  return n;
}

/** One spoken line for the part at `path`: "top: four", plus a hint when it has parts of its own. */
export function announce(root: MathNode, path: number[], style: "teacher" | "over" = "teacher"): string {
  if (!path.length) return sayNode(root, style);
  const parent = nodeAt(root, path.slice(0, -1));
  const part = partsOf(parent)[path[path.length - 1]];
  if (!part) return "";
  const said = sayNode(part.node, style);
  const deeper = partsOf(part.node).length ? `, a ${kindOf(part.node)}. Enter to go inside` : "";
  return `${part.label}: ${said}${deeper}`;
}

export type Key = "Enter" | "Escape" | "ArrowUp" | "ArrowDown" | "ArrowLeft" | "ArrowRight" | "Home" | "End";

/** Moves through the expression. path = null means "not inside". Returns the new path and what to say. */
export function step(root: MathNode, path: number[] | null, key: Key, style: "teacher" | "over" = "teacher"): { path: number[] | null; say: string } {
  if (path === null) {
    if (key !== "Enter") return { path, say: "" };
    if (!partsOf(root).length) return { path, say: `${sayNode(root, style)}. There are no smaller parts.` };
    return { path: [0], say: `Inside the ${kindOf(root)}. ${announce(root, [0], style)}` };
  }
  const parentPath = path.slice(0, -1);
  const parent = nodeAt(root, parentPath);
  const count = partsOf(parent).length;
  const here = path[path.length - 1];
  switch (key) {
    case "ArrowDown":
    case "ArrowRight": {
      if (here + 1 >= count) return { path, say: `${announce(root, path, style)}. That is the last part.` };
      const next = [...parentPath, here + 1];
      return { path: next, say: announce(root, next, style) };
    }
    case "ArrowUp":
    case "ArrowLeft": {
      if (here === 0) return { path, say: `${announce(root, path, style)}. That is the first part.` };
      const prev = [...parentPath, here - 1];
      return { path: prev, say: announce(root, prev, style) };
    }
    case "Home": {
      const first = [...parentPath, 0];
      return { path: first, say: announce(root, first, style) };
    }
    case "End": {
      const last = [...parentPath, count - 1];
      return { path: last, say: announce(root, last, style) };
    }
    case "Enter": {
      const node = nodeAt(root, path);
      if (!partsOf(node).length) return { path, say: `${announce(root, path, style)}. There are no smaller parts.` };
      const inner = [...path, 0];
      return { path: inner, say: `Inside the ${kindOf(node)}. ${announce(root, inner, style)}` };
    }
    case "Escape": {
      if (!parentPath.length) return { path: null, say: `Out of the ${kindOf(root)}. ${sayNode(root, style)}` };
      return { path: parentPath, say: `Back out. ${announce(root, parentPath, style)}` };
    }
    default:
      return { path, say: "" };
  }
}

function glyphIds(node: MathNode | null | undefined, out: number[] = []): number[] {
  if (!node) return out;
  if (node.g) out.push(...node.g);
  for (const k of ["n", "d", "b", "e", "s", "i", "w", "f"] as const) glyphIds(node[k] as MathNode | undefined, out);
  if (Array.isArray(node.c)) node.c.forEach((c) => glyphIds(c, out));
  else if (node.c) glyphIds(node.c, out);
  return out;
}

/** The box on the page that holds one part: the union of its marks (and the bar, for a fraction). */
export function partRect(r: Reading, path: number[] | null): Rect {
  const root = r.tree as MathNode;
  if (!path || !root) return r.bbox;
  const node = nodeAt(root, path);
  const ids = new Set(glyphIds(node));
  const boxes = r.glyphs.filter((g) => ids.has(g.i)).map((g) => g.bbox as Rect);
  if (node?.t === "frac" && node.bar?.length === 4) boxes.push(node.bar as Rect);
  if (!boxes.length) return r.bbox;
  return boxes.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
}
