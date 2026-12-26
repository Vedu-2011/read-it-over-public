import { describe, expect, test } from "vitest";
import { standsThere, type Measure } from "@/lib/place";
import type { Glyph } from "@/lib/types";
import type { TextItem } from "@/lib/webcopy";

// a made-up font: i, l and spaces are 3 wide at size 12, everything else 7
const wide = (s: string) => [...s].reduce((n, ch) => n + (" il".includes(ch) ? 3 : 7), 0);
const measure: Measure = (s) => wide(s);
const item = (str: string, x = 40, y = 700): TextItem => ({ str, x, y, w: wide(str), h: 12 });
/** the reader's boxes for `math` inside `str`, moved `off` to the right */
const read = (str: string, math: string, off = 0, x = 40, y = 700, at = str.indexOf(math)) => ({
  glyphs: [...math].flatMap((ch, k) => {
    const x0 = x + off + wide(str.slice(0, at + k));
    return ch.trim() ? [{ i: at + k, ch, bbox: [x0, y - 3, x0 + wide(ch), y + 9], size: 12, font: "Helvetica" } as Glyph] : [];
  }),
});

describe("standsThere", () => {
  const long = "all will fill it till 12 - 4 = 8 lilies are left";
  test("a box on its math, or a hair beside it, is good", () => {
    expect(standsThere(read(long, "12 - 4 = 8"), [item(long)], measure)).toBe(true);
    expect(standsThere(read(long, "12 - 4 = 8", 3), [item(long)], measure)).toBe(true);
  });
  test("a box beside its math is not", () => {
    for (const off of [-60, -40, -20, 20, 40, 60]) expect(standsThere(read(long, "12 - 4 = 8", off), [item(long)], measure), `${off}`).toBe(false);
  });
  test("the same math twice in one line: both boxes are good", () => {
    const two = "it is 4 + 4 = 8 or, still, 4 + 4 = 8";
    for (const at of [two.indexOf("4 + 4"), two.lastIndexOf("4 + 4")]) expect(standsThere(read(two, "4 + 4 = 8", 0, 40, 700, at), [item(two)], measure)).toBe(true);
  });
  test("letters in another style are the same letters, and every minus is one sign", () => {
    const line = "all will fill it till x - 4 = 8 lilies";
    const r = read(line, "x - 4 = 8");
    expect(standsThere(r, [item(line.replace("x", "\u{1d465}").replace("-", "\u2212"))], measure)).toBe(true);
  });
  test("a page that names its letters another way, or no letters at all, says nothing against the box", () => {
    expect(standsThere(read(long, "12 - 4 = 8"), [item(long.replace("12 - 4 = 8", "## # # # #"))], measure)).toBe(true);
    expect(standsThere(read(long, "12 - 4 = 8", 40), [], measure)).toBe(true);
    expect(standsThere({ glyphs: [] }, [item(long)], measure)).toBe(true);
  });
  test("a font whose letters hang down less, with the same sign on a line close by: the box is still good", () => {
    // seen on a drill sheet: the box says the line is at 698.9, it is at 700, and another = stands at 698.8
    const r = read("4 = 4", "=", 0, 40, 698.9);
    expect(standsThere(r, [item("4 = 4"), item("6 = 6", 200, 698.8)], measure)).toBe(true);
    expect(standsThere(read("4 = 4", "=", 60, 40, 698.9), [item("4 = 4"), item("6 = 6", 200, 698.8)], measure)).toBe(false);
  });
  test("a stacked fraction is looked at row by row", () => {
    const both = (off: number) => ({ glyphs: [...read("3 of", "3", off, 100, 708).glyphs, ...read("4 of", "4", 0, 100, 692).glyphs] });
    const items = [item("3 of", 100, 708), item("4 of", 100, 692)];
    expect(standsThere(both(0), items, measure)).toBe(true);
    expect(standsThere(both(40), items, measure)).toBe(false);
  });
});
