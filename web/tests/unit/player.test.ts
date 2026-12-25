import { describe, expect, it } from "vitest";
import baked from "../../public/samples/baked/ny2023-grade3-page9.json";
import manifest from "../../public/engine/manifest.json";
import { announce, numberWords, partRect, sayNode, step, type MathNode } from "../../components/player/explore";
import { splitSay } from "../../components/player/Finish";
import { cueTarget, firstInView, fixedScript, matchSpot, pickExample, pieceAt, tileStray, todayScript, wordRect } from "../../components/player/script";
import { cropBox, trimCut } from "../../lib/pdf";
import type { Reading } from "../../lib/types";
import type { PageText } from "../../lib/webcopy";

const readings = baked.readings.teacher as unknown as Reading[];
const q16 = readings[0];

// The stored text of Question 16 in its own order (docs/evidence/reading-order-p9-before.txt), at the real positions.
const page: PageText = {
  page: 1,
  items: [
    { str: "Which fraction is equivalent to", x: 60, y: 480, w: 180, h: 12 },
    { str: "?", x: 262, y: 480, w: 6, h: 12 },
    { str: "4", x: 252, y: 487, w: 6, h: 10 },
    { str: "4", x: 252, y: 475, w: 6, h: 10 },
    { str: "A", x: 60, y: 440, w: 8, h: 12 },
    { str: "2", x: 106, y: 446, w: 6, h: 10 },
    { str: "1", x: 106, y: 433, w: 6, h: 10 },
  ],
};

describe("baked New York result", () => {
  it("was made by the engine this site ships", () => {
    expect(baked.engine).toBe(manifest.sha);
  });
  it("holds both spoken styles", () => {
    expect(baked.readings.teacher.map((r) => r.speech)).toEqual(["four fourths", "two over one", "two halves", "four over one", "four halves"]);
    expect(baked.readings.over.map((r) => r.speech)[0]).toBe("four over four");
  });
});

describe("scripts", () => {
  it("today keeps the stored order and joins the marks of one fraction", () => {
    const lines = todayScript([page], readings);
    expect(lines.map((l) => l.text).join(" | ")).toBe("Which fraction is equivalent to ? 4 4 | A 2 1");
    const math = lines[0].pieces.find((p) => p.mathId === "p1-e1");
    expect(math?.text).toBe("4 4");
  });
  it("fixed reads top to bottom with the engine's words where the math sits", () => {
    const lines = fixedScript([page], readings.slice(0, 2));
    expect(lines.map((l) => l.text)).toEqual(["Which fraction is equivalent to four fourths ?", "A two over one"]);
    expect(fixedScript([page], readings).length).toBe(5); // math with no text item around it is still read
  });
  it("a teacher's answer replaces the words, and an unanswered Can't tell keeps the file's text", () => {
    const unsure = readings.map((r, i) => (i === 0 ? { ...r, status: "cant_tell" as const } : r));
    expect(fixedScript([page], unsure)[0].text).toBe("Which fraction is equivalent to 4 4 ?");
    expect(fixedScript([page], unsure)[0].pieces[1].unsure).toBe(true);
    expect(fixedScript([page], unsure, { "p1-e1": "four out of four" })[0].text).toContain("four out of four");
  });
  it("the switch carries on at the same fraction", () => {
    const today = todayScript([page], readings);
    const fixed = fixedScript([page], readings);
    const at = { line: 0, piece: today[0].pieces.findIndex((p) => p.mathId === "p1-e1") };
    const to = matchSpot(today, at, fixed);
    expect(fixed[to.line].pieces[to.piece].text).toBe("four fourths");
    const back = matchSpot(fixed, to, today);
    expect(today[back.line].pieces[back.piece].text).toBe("4 4");
  });
  it("finds the piece and word box for a character", () => {
    const line = fixedScript([page], readings)[0];
    expect(line.pieces[pieceAt(line, line.text.indexOf("four"))].mathId).toBe("p1-e1");
    const r = wordRect(line.pieces[0], 0, 5);
    expect(r[0]).toBe(60);
    expect(r[2]).toBeCloseTo(60 + 180 * (5 / 31));
  });
  it("places a word by measured width, not by character count", () => {
    const line = fixedScript([page], readings)[0];
    const p = line.pieces[0];
    // every "W" is three times as wide as anything else
    const measure = (s: string) => [...s].reduce((n, c) => n + (c === "W" ? 3 : 1), 0);
    const plain = wordRect(p, 0, 5);
    const measured = wordRect({ ...p, text: "WWWWW" + p.text.slice(5) }, 0, 5, measure);
    expect(measured[2]).toBeGreaterThan(plain[2]);
  });
});

describe("Press to hear cue", () => {
  it("sits on the first math with room to its right (a closing ? is fine)", () => {
    expect(cueTarget([page], readings)).toBe("p1-e1");
  });
  it("skips math with an answer choice right next to it, and gives up rather than cover marks", () => {
    const b = q16.bbox as number[];
    const crowded: PageText = { page: 1, items: [...page.items, { str: "A. 2/4", x: b[2] + 12, y: b[1], w: 30, h: 12 }] };
    const onlyFirst = [q16];
    expect(cueTarget([crowded], onlyFirst)).toBeNull();
    const unsure = readings.map((r, i) => (i === 0 ? { ...r, status: "cant_tell" as const } : r));
    expect(cueTarget([page], unsure)).not.toBe("p1-e1");
  });
});

describe("explore by keyboard", () => {
  const tree = q16.tree as MathNode;
  it("goes in, moves top to bottom, and comes out", () => {
    let s = step(tree, null, "Enter");
    expect(s.say).toBe("Inside the fraction. top: four");
    s = step(tree, s.path, "ArrowDown");
    expect(s.say).toBe("bottom: four");
    s = step(tree, s.path, "ArrowDown");
    expect(s.say).toContain("last part");
    s = step(tree, s.path, "ArrowUp");
    expect(s.say).toBe("top: four");
    s = step(tree, s.path, "Escape");
    expect(s.path).toBeNull();
    expect(s.say).toBe("Out of the fraction. four fourths");
  });
  it("lights only the marks of the part", () => {
    const top = partRect(q16, [0]);
    expect(top[1]).toBeGreaterThan((q16.tree as MathNode).bar![1]);
    expect(partRect(q16, null)).toEqual(q16.bbox);
  });
  it("says numbers and nested parts plainly", () => {
    expect(numberWords("1,250")).toBe("one thousand two hundred fifty");
    expect(numberWords("3.05")).toBe("three point zero five");
    const mixed: MathNode = { t: "mixed", w: { t: "num", v: "2" }, f: { t: "frac", n: { t: "num", v: "3" }, d: { t: "num", v: "4" } } };
    expect(sayNode(mixed)).toBe("two and three fourths");
    expect(sayNode(mixed, "over")).toBe("two and three over four");
    expect(announce(mixed, [1])).toBe("fraction: three fourths, a fraction. Enter to go inside");
    const pow: MathNode = { t: "sup", b: { t: "id", v: "x" }, e: { t: "num", v: "2" } };
    expect(sayNode(pow)).toBe("x squared");
    const row = (...c: MathNode[]): MathNode => ({ t: "row", c });
    const [num, op, text] = ["num", "op", "text"].map((t) => (v: string): MathNode => ({ t, v }));
    expect(sayNode(row(op("$"), num("339")))).toBe("three hundred thirty nine dollars");
    expect(sayNode(op("$"))).toBe("dollar sign");
    expect(sayNode(row(num("5"), text("km/hr")))).toBe("five kilometers per hour");
    expect(sayNode(row(num("1"), text("cm"), op("+"), num("12"), text("cm")))).toBe("one centimeter plus twelve centimeters");
    expect(sayNode(row(num("3"), op("+"), text("blank")))).toBe("three plus blank");
    // the same words the engine writes into the PDF for these
    expect(sayNode(row(num("60"), text("miles/hour")))).toBe("sixty miles per hour");
    expect(sayNode(row(op("$"), num("5"), { t: "id", v: "x" }))).toBe("dollars five x");
    expect(sayNode(row({ t: "frac", n: num("3"), d: num("4") }, text("cm")))).toBe("three fourths cm");
    // two different expressions never sound the same
    const x: MathNode = { t: "id", v: "x" };
    const half: MathNode = { t: "frac", n: num("1"), d: num("2") };
    const all: MathNode = { t: "frac", n: row(x, op("+"), num("1")), d: num("2") };
    expect(sayNode(all, "over")).toBe("begin fraction x plus one over two end fraction");
    expect(sayNode(row(x, op("+"), half), "over")).toBe("x plus one over two");
    expect(sayNode({ t: "root", c: row(x, op("+"), num("1")) })).toBe("square root of x plus one end root");
    expect(sayNode({ t: "root", c: num("8"), i: num("3") })).toBe("cube root of eight");
    expect(sayNode(row(op("|"), x, op("|"), op("+"), num("1")))).toBe("absolute value of x end absolute value plus one");
    expect(sayNode({ t: "frac", n: num("20"), d: num("4") })).toBe("twenty over four");
  });
});

describe("the page map", () => {
  it("gives every page one mark, and a page stops needing you once it is answered", async () => {
    const { markLabel, pageMarks } = await import("../../components/player/PageMap");
    const { FAILED_PAGE, NO_FACTS } = await import("../../components/player/reading");
    const reading = (id: string, status: string) => ({ id, status }) as unknown as Reading;
    const page = (readings: Reading[], facts = {}) => ({ readings, facts: { ...NO_FACTS, ...facts }, failed: false });
    const pages = [page([]), page([], { picture: true }), page([reading("a", "ok"), reading("b", "cant_tell")]), page([reading("c", "ok")]), FAILED_PAGE, null];
    const kinds = (answers: Record<string, string>) => pageMarks(pages, 6, answers).map((m) => m.kind);
    expect(kinds({})).toEqual(["none", "picture", "needs", "math", "failed", "waiting"]);
    expect(kinds({ b: "one half" })[2]).toBe("math");
    expect(pageMarks(pages, 6, {}).map(markLabel)).toEqual([
      "Page 1, no math found",
      "Page 2, a picture, check by hand",
      "Page 3, can't tell 1 piece of math",
      "Page 4, 1 piece of math read",
      "Page 5, I could not read it, check by hand",
      "Page 6, not read yet",
    ]);
  });
});

describe("tags on drawings", () => {
  const view = { left: 0, top: 0, width: 100, height: 100 };
  const room = { width: 40, height: 4 };
  it("a crowd of drawings shares one tag, a drawing far away gets its own", async () => {
    const { drawingTags } = await import("../../components/player/pages");
    const box = (left: number, top: number) => ({ left, top, width: 15, height: 10 });
    const tags = drawingTags([box(10, 20), box(30, 20), box(10, 60)], room, view);
    expect(tags.map((t) => t.count)).toEqual([2, 0, 1]);
  });
  it("a tag never runs off the right side or the top of what is on show", async () => {
    const { drawingTags } = await import("../../components/player/pages");
    const [t] = drawingTags([{ left: 70, top: 1, width: 20, height: 10 }], room, view);
    expect(t.fromRight).toBe(true);
    for (const s of t.spots) {
      expect(s.left + s.width).toBeLessThanOrEqual(100);
      expect(s.top).toBeGreaterThanOrEqual(0);
    }
  });
  it("goes below the whole crowd when there is print above it, and never on top of another drawing", async () => {
    const { clearest, drawingTags } = await import("../../components/player/pages");
    const plot = { left: 20, top: 30, width: 50, height: 10 };
    const label = { left: 35, top: 39, width: 20, height: 6 };
    const [t] = drawingTags([plot, label], room, view);
    expect(t.spots[0]).toMatchObject({ left: 20, top: 26 }); // above, when nothing is printed there
    expect(t.spots[1]).toMatchObject({ left: 20, top: 45 }); // under the label, not under the plot
    expect(clearest([0.08, 0, 0.3])).toBe(1);
    expect(clearest([0, 0, 0])).toBe(0);
    expect(clearest([0.08, 0.02, 0.3])).toBe(1); // print everywhere: the spot that hides the least
  });
  it("a tag left of its drawing ends at the drawing, not a tag's width away from it", async () => {
    const { drawingTags } = await import("../../components/player/pages");
    const plot = { left: 50, top: 30, width: 40, height: 10 };
    const [t] = drawingTags([plot], room, view);
    const left = t.spots.find((s) => s.left + s.width === plot.left && s.top === plot.top);
    expect(left?.end).toBe(true);
    const right = t.spots.find((s) => s.left === plot.left + plot.width);
    expect(right?.end ?? false).toBe(false);
  });
});

describe("finish statement", () => {
  it("says plainly where the page stands", async () => {
    const { statement } = await import("../../components/player/Finish");
    expect(statement(5, 0)).toBe("Every piece of math I found is in words in the fixed PDF.");
    expect(statement(5, 1)).toBe("I can't tell one piece of math yet.");
    expect(statement(5, 3)).toBe("I can't tell 3 pieces of math yet.");
    expect(statement(0, 0)).toBe("I found no math to read on this page.");
  });
  it("splits the finish line into what is done and what still needs a person", () => {
    expect(splitSay("Every piece of math I found is in words in the fixed PDF. Check 3 pages by hand.")).toEqual(["Every piece of math I found is in words in the fixed PDF.", "Check 3 pages by hand."]);
    expect(splitSay("I can't tell one piece of math yet. Check 4 pages by hand.")).toEqual(["I can't tell one piece of math yet.", "Check 4 pages by hand."]);
  });
  it("never reads as all done while pages still need a person", async () => {
    const { pagesToCheck, statement } = await import("../../components/player/Finish");
    expect(statement(20, 0, 32, 3)).toBe("Every piece of math I found is in words in the fixed PDF. Check 3 pages by hand.");
    expect(statement(2, 0, 2, 1)).toBe("Every piece of math I found is in words in the fixed PDF. Check one page by hand.");
    expect(statement(1, 0, 2, 1)).toBe("The one piece of math I found is in words in the fixed PDF. Check one page by hand.");
    expect(statement(21, 1, 32, 4)).toBe("I can't tell one piece of math yet. Check 4 pages by hand.");
    expect(statement(21, 2, 32, 1)).toBe("I can't tell 2 pieces of math yet. Check one page by hand.");
    expect(statement(0, 0, 3, 2)).toBe("I found no math I could read. Check 2 pages by hand.");
    expect(statement(5, 0, 1, 0, "in the web copy")).toBe("Every piece of math I found is in words in the web copy.");
    expect(statement(5, 0, 2, 1, "in the web copy")).toBe("Every piece of math I found is in words in the web copy. Check one page by hand.");
    // a page with a picture and a drawing is one page to check, not two
    expect(pagesToCheck({ picture: [4, 9], failed: [], drawings: [{ page: 9, kinds: ["diagram"] }, { page: 2, kinds: ["table"] }], unread: [{ page: 4, spots: 3 }, { page: 7, spots: 1 }] })).toEqual([2, 4, 7, 9]);
  });
});

describe("trimming the picture on a can't tell card", () => {
  const ink = (s: string) => [...s].map((c) => c === "#");
  it("drops empty paper, keeps a word that is whole", () => {
    //                 0         1         2
    expect(trimCut(ink("......##....###........."), 12, 15, 2, 1)).toEqual([5, 16]);
  });
  it("leaves out a word or a line the edge has cut in two", () => {
    expect(trimCut(ink("##...##....###...##...##"), 11, 14, 2, 1)).toEqual([4, 20]);
  });
  it("keeps what runs up to the math without a gap, and never cuts into the frame", () => {
    expect(trimCut(ink("#.#.#.#.###.#.#"), 8, 11, 2, 1)).toEqual([0, 15]);
    expect(trimCut(ink("...............".slice(0, 15)), 4, 9, 2, 0)).toEqual([4, 9]);
  });
});

describe("the picture on a can't tell card", () => {
  it("shows more to the left and right than above and below, with the frame around the marks", () => {
    const { left, top, w, h, frame } = cropBox([300, 420, 600, 390], 1800, 2400, 64);
    expect([left, w]).toEqual([300 - 69 * 3, 300 + 2 * 69 * 3]);
    expect([top, h]).toEqual([390 - 13 * 3, 30 + 2 * 13 * 3]);
    expect(frame).toEqual([300 - 9 - left, 390 - 9 - top, 318, 48]);
  });
  it("does the same when the corners come in another order, shows all four sides on a turned page, and stops at the edge of the page", () => {
    const flat = cropBox([300, 420, 600, 390], 1800, 2400, 64);
    expect(cropBox([600, 390, 300, 420], 1800, 2400, 64)).toEqual(flat);
    const turned = cropBox([300, 390, 600, 420], 1800, 2400, 64, true);
    expect([turned.top, turned.h, turned.w]).toEqual([390 - 69 * 3, 30 + 2 * 69 * 3, flat.w]);
    const edge = cropBox([30, 12, 1790, 40], 1800, 2400, 64);
    expect([edge.left, edge.top, edge.w]).toEqual([0, 0, 1800]);
  });
});

describe("the line shown at the finish", () => {
  const fixed = fixedScript([page], readings);
  const today = todayScript([page], readings);
  const text = (ps: { text: string }[]) => ps.map((p) => p.text).join(" ");
  it("takes the line with real words, in the file's own order and then fixed", () => {
    const x = pickExample(today, fixed)!;
    expect(x.page).toBe(1);
    expect(text(x.said)).toBe("Which fraction is equivalent to ? 4 4");
    expect(text(x.says)).toBe("Which fraction is equivalent to four fourths ?");
    expect(x.says.filter((p) => p.math).map((p) => p.text)).toEqual(["four fourths"]);
  });
  it("gives a \"?\" read out before the math its own tile, as on home, and no other \"?\"", () => {
    const x = pickExample(today, fixed)!;
    const said = tileStray(x);
    expect(said.map((p) => [p.text, p.math])).toEqual([["Which fraction is equivalent to", false], ["?", true], ["4 4", true]]);
    expect(text(said)).toBe(text(x.said)); // the words stay the file's own
    const t = (s: string) => ({ text: s, math: false });
    const m = (s: string) => ({ text: s, math: true });
    const home = [t("What is ?"), m("3 4")]; // it stands there in the fixed line too
    expect(tileStray({ said: home, says: [t("What is ?"), m("three fourths")] })).toBe(home);
    const asked = [t("Did it work? Then"), m("3 4")];
    expect(tileStray({ said: asked, says: [t("Did it work? Then"), m("three fourths")] })).toEqual(asked);
    const stuck = [t("Did it work?"), m("3 4")]; // the end of a word, not one alone
    expect(tileStray({ said: stuck, says: [m("three fourths"), t("Did it work?")] })).toEqual(stuck);
  });
  it("prefers the one the teacher just typed", () => {
    const id = fixed.flatMap((l) => l.pieces).find((p) => p.text === "two over one")!.mathId!;
    expect(text(pickExample(today, fixed, [id])!.says)).toContain("two over one");
  });
  it("leaves a lone mark at the front off both sides", () => {
    const rect: [number, number, number, number] = [0, 0, 1, 1];
    const line = (math: string) => ({
      page: 1,
      text: `? ${math}`,
      pieces: [
        { text: "?", page: 1, rect, mathId: undefined, unsure: false, start: 0 },
        { text: math, page: 1, rect, mathId: "m", unsure: false, start: 2 },
      ],
    });
    const x = pickExample([line("× 3 6")], [line("blank times three sixths")])!;
    expect([text(x.said), text(x.says)]).toEqual(["× 3 6", "blank times three sixths"]);
  });
  it("leaves off a question number that sits at an end of both sides, so only the math moves", () => {
    const at = (x: number): [number, number, number, number] => [x, 0, x + 1, 1];
    const num = { text: "16", page: 1, rect: at(0), start: 0 };
    const ask = { text: "Which fraction is equivalent to", page: 1, rect: at(1), start: 0 };
    const math = (text: string) => ({ text, page: 1, rect: at(2), mathId: "m", start: 0 });
    const line = (pieces: { text: string; page: number; rect: [number, number, number, number]; start: number }[]) => ({ page: 1, text: "", pieces });
    const x = pickExample([line([ask, math("4 4"), num])], [line([num, ask, math("four fourths")])])!;
    expect([text(x.said), text(x.says)]).toEqual(["Which fraction is equivalent to 4 4", "Which fraction is equivalent to four fourths"]);
    // a number inside the sentence stays
    const mid = { text: "has 16 apples and", page: 1, rect: at(1), start: 0 };
    const y = pickExample([line([mid, math("4 4")])], [line([mid, math("four fourths")])])!;
    expect(text(y.says)).toBe("has 16 apples and four fourths");
    // a number that ends the sentence on both sides never moved: it stays
    const tail = { text: "of 9", page: 1, rect: at(3), start: 0 };
    const z = pickExample([line([ask, math("2 3"), tail])], [line([ask, math("two thirds"), tail])])!;
    expect(text(z.says)).toBe("Which fraction is equivalent to two thirds of 9");
  });
  it("leaves off a question number only the fixed side has (the voice skipped its line today)", () => {
    const at = (x: number): [number, number, number, number] => [x, 0, x + 1, 1];
    const num = { text: "16", page: 1, rect: at(0), start: 0 };
    const ask = { text: "Which fraction is equivalent to", page: 1, rect: at(1), start: 0 };
    const math = (text: string) => ({ text, page: 1, rect: at(2), mathId: "m", start: 0 });
    const line = (pieces: { text: string; page: number; rect: [number, number, number, number]; start: number }[]) => ({ page: 1, text: "", pieces });
    const x = pickExample([line([ask, math("4 4")])], [line([num, ask, math("four fourths")])])!;
    expect([text(x.said), text(x.says)]).toEqual(["Which fraction is equivalent to 4 4", "Which fraction is equivalent to four fourths"]);
    const same = pickExample([line([num, ask, math("4 4")])], [line([num, ask, math("four fourths")])])!;
    expect(text(same.says)).toBe("16 Which fraction is equivalent to four fourths"); // both have it: it stays
  });
  it("starts a page at its first line on show, never at a code in the cut-away margin", () => {
    const line = (page: number, y: number) => ({ page, text: "", pieces: [{ text: "x", page, rect: [0, y, 1, y + 1] as [number, number, number, number], start: 0 }] });
    const lines = [line(1, 50), line(2, 99), line(2, 60), line(2, 50), line(3, 50)];
    const shown = (r: number[]) => r[1] < 90;
    expect(firstInView(lines, 1, shown)).toBe(2);
    expect(firstInView(lines, 0, shown)).toBe(0);
    expect(firstInView(lines, 1, () => false)).toBe(1); // nothing on show: the page's own first line, never another page's
    expect(firstInView([], 0, shown)).toBe(0);
  });
  it("cuts a long line to the same words on both sides, whatever order the file stores them in", () => {
    const at = (x: number): [number, number, number, number] => [x, 0, x + 1, 1];
    const words = (n: string, x: number) => ({ text: Array.from({ length: 20 }, (_, i) => `${n}${i}`).join(" "), page: 1, rect: at(x), start: 0 });
    const math = (text: string) => ({ text, page: 1, rect: at(2), mathId: "m", start: 0 });
    const line = (pieces: { text: string; page: number; rect: [number, number, number, number]; start: number }[]) => ({ page: 1, text: "", pieces });
    const x = pickExample([line([words("after", 3), words("before", 1), math("6 3")])], [line([words("before", 1), math("three sixths"), words("after", 3)])])!;
    const plain = (ps: { text: string; math: boolean }[]) => ps.filter((p) => !p.math).flatMap((p) => p.text.split(" ")).filter((w) => w !== "…").sort();
    expect(plain(x.said)).toEqual(plain(x.says));
    expect(text(x.says)).toBe("… before12 before13 before14 before15 before16 before17 before18 before19 three sixths after0 after1 after2 after3 after4 after5 after6 after7 …");
  });
  it("says nothing about a page whose file has its own reading tags", () => {
    expect(pickExample(today, fixed, [], [1])).toBeNull();
  });
  it("never shows a line that still needs a person, and shows nothing when nothing changed", () => {
    const open = readings.map((r) => ({ ...r, status: "cant_tell" as const }));
    expect(pickExample(todayScript([page], open), fixedScript([page], open))).toBeNull();
    expect(pickExample(today, today)).toBeNull();
  });
});
