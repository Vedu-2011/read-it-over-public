import { describe, expect, it } from "vitest";
import { cutText, type Added } from "@/components/player/add";
import { fixedScript, itemRect, todayScript, wordRect } from "@/components/player/script";
import { back, turnBox, turnItems, turnOf, type Turn } from "@/lib/turn";
import { buildWebCopy, type TextItem } from "@/lib/webcopy";
import type { Reading } from "@/lib/types";
import { sampleReading } from "./fixtures";

const TURNS: Turn[] = [0, 1, 2, 3];
const item = (str: string, x: number, y: number, w: number): TextItem => ({ str, x, y, w, h: 12 });
// three lines, the middle one in five runs, as a page that is not turned
const flat = [item("Then rest.", 60, 440, 55), item("= 8 plums.", 225, 470, 60), item("4", 200, 470, 7), item("Sam had", 60, 470, 48), item("-", 175, 470, 4), item("12", 140, 470, 13), item("First solve the sum on this line.", 60, 500, 170)];
const turned = (t: Turn) => turnItems(flat, back(t));
const LINES = ["First solve the sum on this line.", "Sam had 12 - 4 = 8 plums.", "Then rest."];

// two sums and a long line of small print up the left margin, in two runs, right beside them
const beside = [item("1.", 72, 340, 10), item("3 + 4 =", 90, 340, 40), item("2.", 72, 300, 10), item("5 + 8 =", 90, 300, 40)];
const margin: TextItem[] = [{ ...item("Copyright 2024 Sunny Hill Math Books. You may copy this page", 40, 250, 180), turn: 1 }, { ...item("for your own class.", 40, 434, 60), turn: 1 }];
const SUMS = ["1. 3 + 4 =", "2. 5 + 8 =", "Copyright 2024 Sunny Hill Math Books. You may copy this page for your own class."];

describe("a line of small print up the margin", () => {
  it.each(TURNS)("stays out of the lines beside it and does not turn the page (%i quarter turns)", (t) => {
    const page = { page: 1, items: turnItems([margin[0], ...beside, margin[1]], back(t)) };
    expect(fixedScript([page], []).map((l) => l.text)).toEqual(SUMS);
    expect(todayScript([page], []).map((l) => l.text)).toEqual([SUMS[2].slice(0, 60), SUMS[0], SUMS[1], SUMS[2].slice(61)]);
    expect([...buildWebCopy("x", [page], [], {}).matchAll(/<p>([^<]*)<\/p>/g)].map((m) => m[1]).slice(-3)).toEqual(SUMS);
  });

  it("keeps math that stands sideways in its own line", () => {
    const a = { id: "p1-a1", page: 1, bbox: [27, 433, 41, 495], words: "for all", text: "for your own class." } as unknown as Added;
    const page = cutText({ page: 1, items: [...beside, ...margin] }, [a]);
    const r = sampleReading({ id: "p1-a1", page: 1, bbox: a.bbox, speech: "for all", mathml: "", glyphs: [] });
    expect(fixedScript([page], [r]).map((l) => l.text)).toEqual([SUMS[0], SUMS[1], `${SUMS[2].slice(0, 60)} for all`]);
  });
});

describe("math on the height where a sideways line starts", () => {
  it("takes its letters from its own line", () => {
    const glyphs = [..."8+1=9"].map((ch, i) => ({ ch, bbox: [90 + i * 8, 250, 97 + i * 8, 262] })) as unknown as Reading["glyphs"];
    const r = sampleReading({ id: "p1-e1", page: 1, bbox: [90, 250, 129, 262], speech: "eight plus one equals nine", glyphs });
    const page = { page: 1, items: [margin[0], ...beside, item("8+1=9", 90, 250, 39)] };
    expect(fixedScript([page], [r]).map((l) => l.text)).toEqual([SUMS[0], SUMS[1], "eight plus one equals nine", SUMS[2].slice(0, 60)]);
    expect(buildWebCopy("x", [page], [r], {})).toContain(`<p>${SUMS[2].slice(0, 60)}</p>`);
  });
});

describe("a page whose text is turned", () => {
  it("knows which way text runs", () => {
    expect([[12, 0, 0, 12], [0, 12, -12, 0], [-12, 0, 0, -12], [0, -12, 12, 0], [12, 0, 0, -12], [-12, 0, 0, 12], [11, 4, -4, 11]].map(turnOf)).toEqual([0, 1, 2, 3, 0, 0, 0]);
    for (const t of TURNS) expect(turnBox(turnBox([1, 2, 30, 14], t), back(t))).toEqual([1, 2, 30, 14]);
  });

  it.each(TURNS)("reads its lines in the order they are seen (%i quarter turns)", (t) => {
    const page = { page: 1, items: turned(t) };
    expect(fixedScript([page], []).map((l) => l.text)).toEqual(LINES);
    expect(todayScript([page], []).map((l) => l.text)).toContain("Then rest.");
    expect([...buildWebCopy("x", [page], [], {}).matchAll(/<p>([^<]*)<\/p>/g)].map((m) => m[1]).slice(-3)).toEqual(LINES);
  });

  it.each(TURNS)("lights up the word that is said, where it is printed (%i quarter turns)", (t) => {
    const lines = fixedScript([{ page: 1, items: turned(t) }], []);
    const said = lines[1].pieces[4]; // "= 8 plums."
    expect(turnBox(said.rect, t)).toEqual([225, 470, 285, 482]);
    expect(turnBox(wordRect(said, 0, 5), t)).toEqual([225, 470, 255, 482]);
    expect(itemRect(turned(t)[1])).toEqual(said.rect);
  });

  it.each(TURNS)("puts math that was pointed at in its place in the line (%i quarter turns)", (t) => {
    const a = { id: "p1-a1", page: 1, bbox: turnBox([66, 498, 100, 512], back(t)), words: "solve words", text: "solve" } as unknown as Added;
    const page = cutText({ page: 1, items: turned(t) }, [a]);
    const r = sampleReading({ id: "p1-a1", page: 1, bbox: a.bbox, glyphs: [], speech: "solve words", mathml: "" });
    expect(page.items.map((i) => i.str.trim())).toEqual(expect.arrayContaining(["First", "solve", "the sum on this line."]));
    expect(fixedScript([page], [r])[0].text).toBe("First solve words the sum on this line.");
  });
});
