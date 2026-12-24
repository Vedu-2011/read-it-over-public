import { describe, expect, it } from "vitest";
import type { Added } from "@/components/player/add";
import { taggedWords } from "@/components/player/copy";
import { finishSay, statement } from "@/components/player/Finish";
import { markLabel, pageMarks } from "@/components/player/PageMap";
import type { PageInfo } from "@/components/player/pages";
import { contentBox } from "@/components/player/PageView";
import { NO_FACTS, type PageRead } from "@/components/player/reading";
import { standing } from "@/components/player/report";
import { inOrder, spotOf, stillUnread, unreadLine, unreadNote, type Unread } from "@/components/player/unread";
import { sampleReading } from "./fixtures";

const upright = { n: 1, w: 612, h: 792, t: [1, 0, 0, -1, 0, 792] } as unknown as PageInfo;
const turned = { n: 2, w: 792, h: 612, t: [0, 1, 1, 0, 0, 0] } as unknown as PageInfo;
const drawn = (...bbox: Unread["bbox"]): Unread => ({ bbox, kind: "drawn" });
const picture = (...bbox: Unread["bbox"]): Unread => ({ bbox, kind: "picture" });
const A = drawn(100, 600, 120, 620);
const B = drawn(100, 500, 120, 520);
const added = (bbox: Added["bbox"], box: Added["box"] = bbox): Added => ({ id: "p1-a1", page: 1, box, words: "one half", bbox, text: "" });

describe("the line over a page with spots I can't read", () => {
  it("counts them and says what they are", () => {
    expect(unreadLine([A, B, A, B])).toBe("I can’t read 4 spots on this page. They are drawn, not typed.");
    expect(unreadLine([A])).toBe("I can’t read 1 spot on this page. It is drawn, not typed.");
    expect(unreadLine([picture(0, 0, 9, 9)])).toBe("I can’t read 1 spot on this page. It is a picture, not typed.");
    expect(unreadLine([A, picture(0, 0, 9, 9)])).toBe("I can’t read 2 spots on this page. They are drawn or pictures, not typed.");
  });
  it("counts the pages of a long file instead of naming them all", () => {
    const long = Array.from({ length: 230 }, (_, i) => ({ page: i + 1, spots: 10 }));
    expect(unreadNote(long)).toBe("230 pages have 2,300 spots I can’t read. Until you add them, they have no words in the fixed PDF or the web copy.");
    expect(statement(5, 0, 230, 230, undefined, 2300)).toContain("I can’t read 2,300 more spots.");
  });
  it("says it once for a whole file", () => {
    expect(unreadNote([{ page: 3, spots: 1 }])).toBe("Page 3 has 1 spot I can’t read. Until you add it, it has no words in the fixed PDF or the web copy.");
    expect(unreadNote([{ page: 1, spots: 4 }, { page: 2, spots: 1 }])).toBe("Pages 1 and 2 have 5 spots I can’t read. Until you add them, they have no words in the fixed PDF or the web copy.");
  });
});

describe("which spots are left", () => {
  it("a spot is done once a piece added by hand holds it, by its marks or by its box", () => {
    expect(stillUnread([A, B], [added([99, 599, 121, 621])])).toEqual([B]);
    expect(stillUnread([A, B], [added([105, 605, 106, 606], [97, 597, 123, 623])])).toEqual([B]);
    expect(stillUnread([A, B], [added([100, 600, 106, 620])])).toEqual([A, B]);
    expect(stillUnread([A, B], [])).toEqual([A, B]);
  });
  it("gives a box with a little room around it, on turned pages too", () => {
    expect(spotOf(upright, A.bbox)).toEqual([97, 169, 123, 195]);
    expect(spotOf(turned, A.bbox)).toEqual([597, 97, 623, 123]);
  });
  it("goes row by row, each from the left", () => {
    const right = drawn(300, 602, 320, 624); // a little higher than its neighbour on the left, but on the same line
    expect(inOrder(upright, [B, right, A]).map((s) => [s[0], Math.round(s[1])])).toEqual([[97, 169], [297, 165], [97, 269]]);
  });
});

describe("what the finish says with spots left", () => {
  const page = (unread: Unread[], readings = [sampleReading()]): PageRead => ({ readings, facts: { ...NO_FACTS, unread }, failed: false });
  const on = { reading: false, fixReady: true, fixError: null, count: 1, noPdf: false };

  it("never sounds as if all of the math is done", () => {
    const say = finishSay(standing([page([A, B])], {}, null), { ...on, check: 1 });
    expect(say).toBe("The one piece of math I could read is in words in the fixed PDF. I can’t read 2 more spots.");
    for (const n of [1, 2, 5]) expect(statement(n, 0, 3, 1, undefined, 4)).not.toMatch(/every|all|both/i);
    expect(statement(5, 0, 3, 1, "in the web copy", 1)).toBe("The 5 pieces of math I could read are in words in the web copy. I can’t read 1 more spot.");
  });
  it("says every piece again once there are none", () => {
    expect(finishSay(standing([page([])], {}, null), { ...on, check: 0 })).toBe("The one piece of math I found is in words in the fixed PDF.");
  });
  it("marks the page on the map as one to check", () => {
    const marks = pageMarks([page([A, B]), page([]), page([A], []), null], 4, {});
    expect(marks.map((m) => m.kind)).toEqual(["unread", "math", "unread", "waiting"]);
    expect(markLabel(marks[0])).toBe("Page 1, 1 piece of math read, 2 spots I can't read");
    expect(markLabel(marks[2])).toBe("Page 3, no math I could read, 1 spot I can't read");
    expect(markLabel(marks[1])).toBe("Page 2, 1 piece of math read");
  });
});

it("a spot is never cut away with the empty margins", () => {
  const items = [{ str: "Find the sum of these two numbers.", x: 200, y: 400, w: 200, h: 12 }] as never;
  const crop = contentBox(upright, items, [], [A])!;
  expect(crop.left).toBeLessThanOrEqual((100 / 612) * 100);
  expect(crop.top).toBeLessThanOrEqual(((792 - 620) / 792) * 100);
});

it("a tagged file with spots I can't read never says the web copy has all of it", () => {
  expect(taggedWords(3, 0)).toContain("The web copy has all of it.");
  expect(taggedWords(3, 0, 0, 2)).toContain("The web copy has the 3 pieces I could read.");
  expect(taggedWords(1, 0, 0, 2)).toContain("The web copy has the one piece I could read.");
  expect(taggedWords(3, 0, 0, 2)).not.toContain("all of it");
});
