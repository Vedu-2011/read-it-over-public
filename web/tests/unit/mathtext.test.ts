import { describe, expect, test } from "vitest";
import { ownText } from "@/lib/mathtext";
import type { Reading } from "@/lib/types";
import { buildWebCopy, type TextItem } from "@/lib/webcopy";
import { fixedScript } from "@/components/player/script";
import cases from "../fixtures/words-beside-math.json";
import { sampleReading } from "./fixtures";

// Real lines from four worksheets where one run of text holds both words and math, with the reader's own marks for each.
const lines = cases as unknown as { file: string; page: number; items: TextItem[]; readings: Reading[] }[];
const at = (file: string, page: number) => lines.find((l) => l.file === file && l.page === page)!;
const copy = (l: (typeof lines)[number]) => buildWebCopy("t", [l], l.readings.map((r) => ({ ...r, status: "ok" as const })), {});
/** the page's own words in the copy: everything but the math */
const words = (html: string) =>
  html
    .slice(html.indexOf("</h2>") + 5, html.indexOf("</section>"))
    .replace(/<math[\s\S]*?<\/math>|<span role="math"[\s\S]*?<\/span>/g, "[math]")
    .replace(/<[^>]+>/g, "\n")
    .replace(/\n+/g, "\n")
    .trim()
    .split("\n");
const letters = (s: string) => [...s.replace(/\s+/g, "")].sort().join("");

describe("words that share a run of text with math", () => {
  test.each(lines.map((l) => [`${l.file} p${l.page}`, l] as const))("%s: no letter is lost and none is said twice", (_, l) => {
    const runs = ownText(l.items, l.readings);
    expect(letters(runs.map((r) => r.str).join(""))).toBe(letters(l.items.map((i) => i.str).join("")));
    for (const r of l.readings) expect(letters(runs.filter((x) => x.math === r.id).map((x) => x.str).join(""))).toBe(letters(r.glyphs.map((g) => g.ch).join("")));
  });

  test("the words in front stay (SAMPLE lines: radiation doses)", () => {
    const w = words(copy(at("sm67-7p76", 2)));
    expect(w).toContain("lifetime ,your total dose will be [math].");
    expect(w).toContain("Answer: Ordinary jet: [math].");
    expect(w).toContain("Concorde: [math].");
    expect(w).toContain("so [math].");
  });

  test("a full stop stays, right after the math", () => {
    expect(words(copy(at("amsi-lineq", 10))).some((l) => l.endsWith("[math]."))).toBe(true);
    expect(words(copy(at("amsi-decimals", 10)))).toContain("to the right and inserting zeros where necessary. For example: [math].");
  });

  test("math at the end of a line of words is not printed twice", () => {
    expect(words(copy(at("amsi-lineq", 5)))).toEqual([expect.stringContaining("such as [math]. Here, the")]);
    expect(words(copy(at("amsi-decimals", 14)))).toEqual(["Find [math]"]);
  });

  test("the voice keeps the same words", () => {
    const l = at("sm35-4p50", 2);
    const said = fixedScript([l], l.readings, {}).map((x) => x.text);
    expect(said[0]).toMatch(/^Answer: begin fraction/);
    expect(said[1]).toMatch(/^Answer: Height = 80 mm = 336 cm or 3\.4 meters so area is$/);
  });

  test("math boxed by hand has no marks of its own: its text is taken by place", () => {
    const items = [{ str: "4", x: 102, y: 505, w: 5, h: 8 }, { str: "cats", x: 130, y: 505, w: 20, h: 8 }];
    expect(ownText(items, [sampleReading({ glyphs: [] })]).map((i) => i.math)).toEqual(["p1-e1", undefined]);
  });

  test("a sign the file spells its own way still belongs to the math", () => {
    const g = (ch: string, x: number, i: number) => ({ i, ch, bbox: [x, 500, x + 6, 510] as [number, number, number, number], size: 10, font: "f" });
    const r = sampleReading({ bbox: [40, 500, 66, 510], glyphs: [g("6", 40, 0), g("×", 50, 1), g("4", 60, 2)] });
    const runs = ownText([{ str: "so 6 \uf0b4 4.", x: 26, y: 500, w: 43, h: 10 }], [r]);
    expect(runs.map((x) => [x.str.trim(), x.math])).toEqual([["so", undefined], ["6 \uf0b4 4", "p1-e1"], [".", undefined]]);
  });

  test("a mark its font can't name, or a blank one, still leaves the words around it", () => {
    const g = (ch: string | null, x: number, i: number) => ({ i, ch, bbox: [x, 500, x + 6, 510] as [number, number, number, number], size: 10, font: "f" });
    const items = [{ str: "so 6 \ufffd 4.", x: 26, y: 500, w: 43, h: 10 }];
    const math = sampleReading({ status: "cant_tell", speech: null, bbox: [40, 500, 66, 510], glyphs: [g("6", 40, 0), g(null, 50, 1), g("4", 60, 2)] });
    expect(ownText(items, [math]).map((x) => [x.str.trim(), x.math])).toEqual([["so", undefined], ["6 \ufffd 4", "p1-e1"], [".", undefined]]);
    expect(buildWebCopy("t", [{ page: 1, items }], [math], {})).toContain("so ");
    const blank = sampleReading({ bbox: [40, 500, 66, 510], glyphs: [g(" ", 40, 0), g("", 50, 1)] });
    expect(ownText(items, [blank]).map((x) => x.str)).toEqual(["so 6 \ufffd 4."]);
  });
});
