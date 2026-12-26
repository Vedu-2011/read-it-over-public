import { finishSay, savedSay } from "../../components/player/Finish";
import { describe, expect, it } from "vitest";
import { asReading, cutText, fromPdf, isAdded, keySpot, MIN_SPOT, moved, nextId, overDrawing, shiftSpot, spotAt, textLines, tidySpot, toPdf, whyNot, type Added, type Spot } from "@/components/player/add";
import type { PageInfo } from "@/components/player/pages";
import { standing } from "@/components/player/report";
import type { Look } from "@/lib/types";
import type { TextItem } from "@/lib/webcopy";
import { sampleReading } from "./fixtures";

// pdf.js viewport matrices for a 612 x 792 page, upright and turned a quarter
const upright = { n: 1, w: 612, h: 792, t: [1, 0, 0, -1, 0, 792] } as unknown as PageInfo;
const turned = { n: 2, w: 792, h: 612, t: [0, 1, 1, 0, 0, 0] } as unknown as PageInfo;
const item = (str: string, x: number, y: number, w: number): TextItem => ({ str, x, y, w, h: 12 }) as TextItem;
const added = (over: Partial<Added> = {}): Added => ({ id: "p1-a1", page: 1, box: [0, 0, 1, 1], words: "five n", bbox: [100, 500, 112, 512], text: "5n", ...over });

describe("the box a teacher moves", () => {
  it("keeps its corners in order, on the page and big enough to see", () => {
    expect(tidySpot(upright, [50, 60, 10, 20])).toEqual([10, 20, 50, 60]);
    const edge = tidySpot(upright, [700, 900, 700, 900]);
    expect(edge).toEqual([612 - MIN_SPOT, 792 - MIN_SPOT, 612, 792]);
  });
  it("stops at the edge and keeps its size when it moves", () => {
    expect(shiftSpot(upright, [10, 10, 50, 30], -100, 0)).toEqual([0, 10, 40, 30]);
    const [a, b, c, d] = spotAt(upright, 0, 792);
    expect([a, d, c - a, d - b]).toEqual([0, 792, 84, 44]);
  });
  it("moves with the arrow keys, changes size with Shift, and leaves other keys alone", () => {
    const s: Spot = [100, 100, 140, 120];
    expect(keySpot(upright, s, "ArrowRight", false)).toEqual([104, 100, 144, 120]);
    expect(keySpot(upright, s, "ArrowRight", true)).toEqual([100, 100, 144, 120]);
    expect(keySpot(upright, [100, 100, 108, 108], "ArrowLeft", true)).toEqual([100, 100, 108, 108]);
    expect(keySpot(upright, s, "Tab", false)).toBeNull();
  });
  it.each([["upright", upright], ["turned", turned]] as const)("goes to PDF points and back on a page that is %s", (_, info) => {
    const s: Spot = [30, 40, 130, 90];
    fromPdf(info, toPdf(info, s)).forEach((v, i) => expect(v).toBeCloseTo(s[i], 2));
  });
});

describe("the list of lines", () => {
  it("joins the pieces of one line from left to right, top line first", () => {
    const lines = textLines(upright, [item("k long.", 200, 600, 40), item("low", 60, 500, 20), item("5n and", 150, 600, 40)]);
    expect(lines.map((l) => l.label)).toEqual(["5n and k long.", "low"]);
    expect(lines[0].spot[0]).toBeCloseTo(150);
    expect(lines[0].spot[2]).toBeCloseTo(240);
  });
  it("cuts a very long line's name, not its box", () => {
    const [l] = textLines(upright, [item("word ".repeat(30), 60, 600, 480)]);
    expect(l.label.endsWith("…")).toBe(true);
    expect(l.spot[2] - l.spot[0]).toBeCloseTo(480);
  });
});

describe("the page's text around an added piece", () => {
  const text = { page: 1, items: [item("sides are 5n and 3k long", 40, 500, 144)] } as Parameters<typeof cutText>[0];
  it("stands alone, and no word beside it is lost", () => {
    const cut = cutText(text, [added({ bbox: [100, 497, 112, 512] })]);
    expect(cut.items.map((i) => i.str.trim())).toEqual(["sides are", "5n", "and 3k long"]);
  });
  it("is left alone when the piece is on another page, or took no letters", () => {
    expect(cutText(text, [added({ page: 2 })])).toBe(text);
    expect(cutText(text, [added({ text: "" })])).toBe(text);
  });
});

describe("what is counted", () => {
  const page = { readings: [sampleReading(), sampleReading({ id: "p1-e2", status: "cant_tell", why: "low_confidence", glyphs: [{ i: 7 }, { i: 8 }] as never })], facts: { picture: false, blank: false, tagged: false, broken: false, drawings: [], unread: [] } };
  const pages = [page] as unknown as Parameters<typeof standing>[0];
  it("keeps added pieces apart from what the app found", () => {
    const before = standing(pages, {}, null);
    const after = standing(pages, {}, null, [added()]);
    expect([after.found, after.read, after.left]).toEqual([before.found, before.read, before.left]);
    expect([before.added, after.added]).toEqual([0, 1]);
  });
  it("a piece that stands in for a can't tell one leaves nothing waiting, and still is not one the app read", () => {
    const s = standing(pages, {}, null, [added({ holds: { glyphs: [7, 8], lines: [], groups: [] } })]);
    expect([s.found, s.read, s.left, s.added]).toEqual([2, 1, 0, 1]);
  });
  it("a piece over only some of its marks leaves the can't tell one waiting; the rest in a second piece settles it", () => {
    const one = added({ holds: { glyphs: [7], lines: [], groups: [] } });
    const rest = added({ id: "p1-a2", holds: { glyphs: [8], lines: [], groups: [] } });
    const other = { ...rest, page: 2 };
    expect(standing(pages, {}, null, [one]).left).toBe(1);
    expect(standing(pages, {}, null, [one, other]).left).toBe(1);
    expect(standing(pages, {}, null, [one, rest]).left).toBe(0);
  });
});

describe("the big line on the finish", () => {
  const maybe = sampleReading({ id: "p1-e2", status: "cant_tell", why: "low_confidence", glyphs: [{ i: 7 }] as never });
  const facts = { picture: false, blank: false, tagged: false, broken: false, drawings: [], unread: [] };
  const file = (readings: unknown[]) => [{ readings, facts }] as unknown as Parameters<typeof standing>[0];
  const mine = added({ holds: { glyphs: [7], lines: [], groups: [] } });
  const kept = { formulas_written: ["p1-e1"], formulas_skipped: [] };
  const refused = { ...kept, added_skipped: [{ id: mine.id, why: "page_broken" }] };
  type Report = Parameters<typeof standing>[2];
  const on = { reading: false, fixReady: true, fixError: null, count: 1, check: 0, noPdf: false };
  it("says the web copy when the piece that stands in for a can't tell one did not fit the PDF", () => {
    const both = file([sampleReading(), maybe]);
    expect(finishSay(standing(both, {}, kept as unknown as Report, [mine]), on)).toBe("Every piece of math I found is in words in the fixed PDF.");
    expect(finishSay(standing(both, {}, refused as unknown as Report, [mine]), on)).toBe("Every piece of math I found is in words in the web copy.");
  });
  it("says the web copy when none of what I read fit the PDF and only the added piece did", () => {
    const s = standing(file([sampleReading()]), {}, { formulas_written: [], formulas_skipped: [], added_skipped: [] } as unknown as Report, [added()]);
    expect([s.inPdf, s.addedInPdf, s.read]).toEqual([0, 1, 1]);
    expect(finishSay(s, on)).toBe("The one piece of math I found is in words in the web copy.");
  });
  it("says first that no words are in the PDF, before what is left or done", () => {
    const wrote = (ids: string[]) => ({ formulas_written: ids, formulas_skipped: [] }) as unknown as Report;
    const open = standing(file([maybe]), {}, null);
    expect(finishSay(open, { ...on, fixReady: false })).toBe("No words are in the PDF yet. I can't tell one piece of math yet."); // true before the PDF is written too
    const again = [{ readings: [maybe], facts: { ...facts, tagged: true } }] as unknown as Parameters<typeof standing>[0]; // it may hold words from before
    expect(finishSay(standing(again, {}, wrote([])), on)).toBe("I put no new words in the PDF yet. I can't tell one piece of math yet.");
    expect(finishSay(standing(file([sampleReading(), maybe]), {}, wrote([])), { ...on, noPdf: true })).toBe("No words are in the PDF yet. I can't tell one piece of math yet.");
    expect(finishSay(standing(file([sampleReading(), maybe]), {}, wrote(["p1-e1"])), on)).toBe("I can't tell one piece of math yet.");
    expect(finishSay(standing(file([sampleReading()]), {}, wrote([])), { ...on, noPdf: true })).toBe("No words are in the PDF. The one piece of math I found is in words in the web copy.");
    expect(finishSay(standing(file([]), {}, null), on)).toBe("I found no math to read on this page."); // nothing to put in
    expect(finishSay(open, { ...on, reading: true })).toBe("I'm still reading this file.");
  });
  it("waits for the PDF before it says where a piece that stands in for a can't tell one went", () => {
    const both = standing(file([sampleReading(), maybe]), {}, null, [mine]);
    expect(finishSay(both, { ...on, fixReady: false })).toBe("I'm writing the math into your PDF.");
  });
  it("never claims for the app what only a person put into words", () => {
    const one = standing(file([maybe]), {}, { formulas_written: [], formulas_skipped: [] } as unknown as Report, [mine]);
    expect(finishSay(one, on)).toBe("The math you added is in the fixed PDF.");
  });
  it("does not say an added piece is in the PDF before the PDF is written", () => {
    const none = standing(file([]), {}, null, [mine]);
    expect(finishSay(none, { ...on, fixReady: false })).toBe("I'm writing the math into your PDF.");
    expect(finishSay(none, { ...on, fixReady: false, fixError: "no", noPdf: true })).toBe("The math you added is in the web copy.");
    expect(finishSay(none, on)).toBe("The math you added is in the fixed PDF.");
  });
});

describe("what the saved line says", () => {
  it("calls the PDF fixed only when I put words in it", () => {
    const none = "PDF saved, but I put no new math words in it. Check your downloads.";
    expect(savedSay("pdf", { inPdf: 3, addedInPdf: 0 })).toBe("Fixed PDF saved. Check your downloads.");
    expect(savedSay("pdf", { inPdf: 0, addedInPdf: 1 })).toBe("Fixed PDF saved. Check your downloads.");
    expect(savedSay("pdf", { inPdf: 1, addedInPdf: 0 })).toBe("Fixed PDF saved. Check your downloads.");
    expect(savedSay("pdf", { inPdf: 0, addedInPdf: 0 })).toBe(none);
    expect(savedSay("web", { inPdf: 0, addedInPdf: 0 })).toBe("Web copy saved. Check your downloads.");
  });
});

describe("small things", () => {
  it("never gives a removed piece's number to a new one on top of a kept one", () => {
    expect(nextId([], 3)).toBe("p3-a1");
    expect(nextId([added({ id: "p1-a1" }), added({ id: "p2-a4" })], 1)).toBe("p1-a5");
    expect([isAdded("p1-a5"), isAdded("p1-e5")]).toEqual([true, false]);
  });
  it("looks like a reading to the rest of the page", () => {
    expect(asReading(added())).toMatchObject({ id: "p1-a1", status: "ok", speech: "five n", tree: null });
  });
  it("covers a drawing only when it holds nearly all of it", () => {
    expect(overDrawing(added({ bbox: [0, 0, 100, 100] }), [5, 5, 95, 95])).toBe(true);
    expect(overDrawing(added({ bbox: [0, 0, 40, 100] }), [5, 5, 95, 95])).toBe(false);
  });
  it("gives every reason as a plain sentence, with no code names in it", () => {
    for (const why of ["nothing_here", "part_of_a_picture", "part_of_a_drawing", "inside_form_xobject", "page_commands_broken", "already_spoken", "tag_has_its_own_words", "would_push_out_another_piece", "math_crosses_two_tags", "something_new"]) {
      expect(whyNot(why)).toMatch(/^[A-Z].*\.$/);
      expect(whyNot(why)).not.toContain("_");
    }
  });
});

describe("changing a piece", () => {
  const under = (glyphs: number[], why = "") => ({ why, holds: { glyphs, lines: [], groups: [] } }) as unknown as Look;
  const piece = added({ holds: { glyphs: [7, 8], lines: [], groups: [] } });
  it("says the words move only when the new box shares no mark with the old one", () => {
    expect(moved(piece, under([7, 8]))).toBe(false);
    expect(moved(piece, under([8, 9]))).toBe(false);
    expect(moved(piece, under([20, 21]))).toBe(true);
  });
  it("says nothing for a new piece, an empty spot, or before the look is done", () => {
    expect(moved(null, under([20]))).toBe(false);
    expect(moved(piece, under([], "nothing_here"))).toBe(false);
    expect(moved(added({ holds: { glyphs: [], lines: [], groups: [] } }), under([20]))).toBe(false);
    expect(moved(piece, null)).toBe(false);
  });
});
