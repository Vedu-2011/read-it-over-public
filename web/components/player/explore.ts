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
  "+": "plus", "-": "minus", "−": "minus", "–": "minus", "×": "multiplied by", "·": "multiplied by", "*": "multiplied by", "÷": "divided by",
  "/": "divided by", "=": "equals", "<": "is less than", ">": "is greater than", "≤": "is less than or equal to",
  "≥": "is greater than or equal to", "≠": "is not equal to", "(": "open parenthesis", ")": "close parenthesis",
  "[": "open bracket", "]": "close bracket", ",": "comma", "%": "percent", "|": "absolute value", "π": "pi", "!": "factorial",
  ":": "to", "°": "degrees", "?": "question mark",
  "$": "dollar sign", "{": "open brace", "}": "close brace", "→": "maps to", ".": "point", "⋅": "multiplied by", "•": "multiplied by",
};
// Units printed short, said the way the engine says them (engine/tree.py UNIT_WORDS): one, more than one.
const UNITS: Record<string, [string, string]> = {
  m: ["meter", "meters"], cm: ["centimeter", "centimeters"], mm: ["millimeter", "millimeters"], km: ["kilometer", "kilometers"],
  kg: ["kilogram", "kilograms"], mg: ["milligram", "milligrams"], ml: ["milliliter", "milliliters"], ft: ["foot", "feet"],
  yd: ["yard", "yards"], mi: ["mile", "miles"], lb: ["pound", "pounds"], oz: ["ounce", "ounces"], hr: ["hour", "hours"],
};

/** Words in a row, after what stands before them: "5 cm" is "five centimeters", "60 miles/hour" is "sixty miles per hour".
 *  A short unit after anything but a number is said as written, because the engine writes it that way too. */
function sayText(v: string, before?: MathNode | null): string {
  const text = v.toLowerCase();
  const which = before?.v === "1" ? 0 : 1;
  if (before?.t === "num" && UNITS[text]) return UNITS[text][which];
  const [top, bottom, more] = text.split("/");
  if (!top || !bottom || more !== undefined) return text;
  return `${UNITS[top]?.[which] ?? top} per ${UNITS[bottom]?.[0] ?? bottom}`;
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
  if (!/^\d*(\.\d*)?$/.test(s) || !/\d/.test(s)) return raw;
  const [whole = "", frac] = s.split(".");
  let n = Number(whole);
  let words: string;
  if (!Number.isSafeInteger(n) || n >= 1e12 || /^0\d/.test(whole)) // "007" is read digit by digit
    words = whole.split("").map((d) => ONES[+d]).join(" ");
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
  if (frac !== undefined) words += frac ? " point " + frac.split("").map((d) => ONES[+d]).join(" ") : " point";
  return words;
}

// The rest follows engine/speech.py word for word, so a part never sounds like something else: "begin fraction … end fraction"
// keeps (x + 1)/2 apart from x + 1/2. tests/real/words.mjs holds the two against each other on real files.
const isNum = (n: MathNode | null | undefined, v: string) => n?.t === "num" && n.v === v;
const isPlain = (n: MathNode | null | undefined) => !!n && (n.t === "num" || n.t === "id" || (n.t === "text" && n.v === "blank"));
const kidsOf = (n: MathNode | null | undefined): MathNode[] => (n?.t === "row" && Array.isArray(n.c) ? n.c : []);
const isOp = (n: MathNode | undefined, chars: string) => n?.t === "op" && !!n.v && chars.includes(n.v);

/** "twenty fourths" could be heard as 1/24, so those say "over". Same rule as the engine's ordinal_allowed. */
function ordinalFor(n?: MathNode, d?: MathNode): string | null {
  const plain = (x?: MathNode) => x?.t === "num" && /^(0|[1-9]\d*)$/.test(x.v ?? "");
  if (!plain(n) || !plain(d)) return null;
  const bottom = Number(d!.v);
  const names = ORD[bottom];
  if (!names) return null;
  const top = numberWords(n!.v!).split(" ");
  const last = top[top.length - 1];
  if (bottom === 100 ? top.length > 1 : ["hundred", "thousand", "million", "billion"].includes(last) || (TENS.includes(last) && bottom < 10)) return null;
  return names[n!.v === "1" ? 0 : 1];
}

/** A part said with no end words needs them when the next part would sound like it is still inside. */
function openTail(node: MathNode): string {
  if (node.t === "root" && isPlain(node.c as MathNode)) return "end root";
  if (node.t === "sup" && isPlain(node.e) && !isNum(node.e, "2") && !isNum(node.e, "3")) return "end power";
  if (node.t === "sub" && isPlain(node.s)) return "end sub";
  return "";
}

/** The parts of a row in one breath: "$339" is "three hundred thirty nine dollars", "1 cm" is "one centimeter". */
function sayRow(kids: MathNode[], style: "teacher" | "over"): string {
  const out: string[] = [];
  let barOpen = false;
  for (let k = 0; k < kids.length; k++) {
    const [before, node, next, after] = [kids[k - 1], kids[k], kids[k + 1], kids[k + 2]];
    const amount = isOp(node, "$") && (next?.t === "num" || next?.t === "mixed") && (!before || (before.t === "op" && !isOp(before, ")]}|%$"))) && (!after || (after.t === "op" && !isOp(after, "([{|$%°!")));
    if (amount) {
      out.push(sayNode(next, style), isNum(next, "1") ? "dollar" : "dollars");
      k++;
    } else if (isOp(node, "|")) {
      barOpen = !barOpen;
      out.push(barOpen ? "absolute value of" : "end absolute value");
    } else if (isOp(node, "$")) out.push("dollars"); // "$5x" keeps the printed order
    else if (node.t === "text") out.push(sayText(node.v ?? "", before));
    else {
      out.push(sayNode(node, style));
      if (next && (next.t !== "op" || isOp(next, "([{|"))) out.push(openTail(node));
    }
  }
  return out.filter(Boolean).join(" ");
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
      return (node.v ?? "").toLowerCase();
    case "text":
      return (node.v ?? "").toLowerCase();
    case "row":
      return sayRow(kidsOf(node), style);
    case "frac": {
      const name = style === "teacher" ? ordinalFor(node.n, node.d) : null;
      if (name) return `${sayNode(node.n)} ${name}`;
      const said = `${sayNode(node.n, style)} over ${sayNode(node.d, style)}`;
      return isPlain(node.n) && isPlain(node.d) ? said : `begin fraction ${said} end fraction`;
    }
    case "sup": {
      const kids = kidsOf(node.b);
      const wrapped = isPlain(node.b) || (isOp(kids[0], "(") && isOp(kids[kids.length - 1], ")"));
      const base = wrapped ? sayNode(node.b, style) : `open parenthesis ${sayNode(node.b, style)} close parenthesis`;
      if (isNum(node.e, "2")) return `${base} squared`;
      if (isNum(node.e, "3")) return `${base} cubed`;
      return `${base} to the power of ${sayNode(node.e, style)}${isPlain(node.e) ? "" : " end power"}`;
    }
    case "sub":
      return `${sayNode(node.b, style)} sub ${sayNode(node.s, style)}${isPlain(node.s) ? "" : " end sub"}`;
    case "root": {
      const inner = node.c as MathNode;
      const head = !node.i ? "square root of" : isNum(node.i, "3") ? "cube root of" : `root index ${sayNode(node.i, style)} of`;
      return `${head} ${sayNode(inner, style)}${isPlain(inner) ? "" : " end root"}`;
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
