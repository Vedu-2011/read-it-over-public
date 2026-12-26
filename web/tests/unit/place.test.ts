import { describe, expect, test } from "vitest";
import { placeOf, type Measure } from "@/lib/place";
import type { Glyph } from "@/lib/types";
import type { TextItem } from "@/lib/webcopy";

// a made-up font: i, l and spaces are 3 wide at size 12, everything else 7. The reader takes every letter to be 6 wide.
const wide = (s: string) => [...s].reduce((n, ch) => n + (" il".includes(ch) ? 3 : 7), 0);
const measure: Measure = (s) => wide(s);
const item = (str: string, x = 40, y = 700): TextItem => ({ str, x, y, w: wide(str), h: 12 });
/** the reader's own boxes for `math` inside `str`, half a letter size for each letter */
const read = (str: string, math: string, x = 40, y = 700, at = str.indexOf(math)) => {
  const glyphs: Glyph[] = [...math].flatMap((ch, k) => (ch.trim() ? [{ i: at + k, ch, bbox: [x + 6 * (at + k), y - 3, x + 6 * (at + k + 1), y + 9], size: 12, font: "Helvetica" } as Glyph] : []));
  return { glyphs, bbox: [glyphs[0].bbox[0], y, glyphs.at(-1)!.bbox[2], y + 8.4] as [number, number, number, number] };
};

describe("placeOf", () => {
  const long = "all will fill it till 12 - 4 = 8 lilies are left";
  test("finds the math where it really stands, not where the reader counted it", () => {
    const from = 40 + wide("all will fill it till ");
    expect(read(long, "12 - 4 = 8").bbox[0]).toBeGreaterThan(from + 30);
    expect(placeOf(read(long, "12 - 4 = 8"), [item(long)], measure)).toEqual([from, 700, from + wide("12 - 4 = 8"), 708.4]);
  });
  test("the same math twice in one line: the letters before it tell which", () => {
    const two = "it is 4 + 4 = 8 or, still, 4 + 4 = 8";
    const second = two.lastIndexOf("4 + 4");
    expect(placeOf(read(two, "4 + 4 = 8", 40, 700, second), [item(two)], measure)![0]).toBeCloseTo(40 + wide(two.slice(0, second)));
  });
  test("twice, and nothing tells which: no place", () => {
    const two = "it is 4 + 4 = 8 or, still, 4 + 4 = 8";
    const r = read(two, "4 + 4 = 8", 90); // neither of them starts there
    expect(placeOf(r, [item(two)], measure)).toBeNull();
  });
  test("not on the page, on another line, or a mark with no letter: no place", () => {
    expect(placeOf(read(long, "12 - 4 = 8"), [item(long.replace("8", "9"))], measure)).toBeNull();
    expect(placeOf(read(long, "12 - 4 = 8"), [item(long, 40, 690)], measure)).toBeNull();
    const r = read(long, "12 - 4 = 8");
    r.glyphs[2].ch = null;
    expect(placeOf(r, [item(long)], measure)).toBeNull();
    expect(placeOf(r, [], measure)).toBeNull();
  });
  test("a stacked fraction in its place keeps its bar", () => {
    const top = read("3", "3", 100, 708);
    const low = read("4", "4", 100, 692);
    const r = { glyphs: [...top.glyphs, ...low.glyphs], bbox: [98, 692, 109, 716.4] as [number, number, number, number] };
    const others = [item("1", 60, 708), item("4", 60, 692)];
    expect(placeOf(r, [item("3", 100, 708), item("4", 100, 692), ...others], measure)).toEqual([98, 692, 109, 716.4]);
  });
});
