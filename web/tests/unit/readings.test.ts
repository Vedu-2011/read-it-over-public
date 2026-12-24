import { describe, expect, test } from "vitest";
import { guessOf, orderForReview, whyText } from "@/lib/readings";
import { sampleReading } from "./fixtures";

describe("orderForReview", () => {
  test("puts Can't tell first, then page, then top to bottom, then left to right", () => {
    const a = sampleReading({ id: "low-left", bbox: [10, 100, 20, 120] });
    const b = sampleReading({ id: "high-right", bbox: [300, 600, 310, 620] });
    const c = sampleReading({ id: "high-left", bbox: [10, 600, 20, 620] });
    const d = sampleReading({ id: "page2", page: 2, bbox: [10, 700, 20, 720] });
    const e = sampleReading({ id: "unsure", page: 2, status: "cant_tell", why: "low_confidence" });
    expect(orderForReview([a, b, c, d, e]).map((r) => r.id)).toEqual(["unsure", "high-left", "high-right", "low-left", "page2"]);
  });

  test("does not change the input array", () => {
    const list = [sampleReading({ id: "x", page: 2 }), sampleReading({ id: "y", page: 1 })];
    orderForReview(list);
    expect(list.map((r) => r.id)).toEqual(["x", "y"]);
  });
});

describe("whyText", () => {
  test("gives a plain sentence for each reason", () => {
    expect(whyText(sampleReading({ status: "cant_tell", why: "unknown_symbol" }))).toMatch(/symbol/);
    expect(whyText(sampleReading({ status: "cant_tell", why: null, problems: ["a mark was left over"] }))).toBe("a mark was left over");
  });
});

describe("guessOf", () => {
  test("a guess that holds a broken character is no guess", () => {
    expect(guessOf(sampleReading({ speech: "seven \ufffd two" }))).toBe("");
    expect(guessOf(sampleReading({ speech: "seven \uf0b4 two" }))).toBe("");
    expect(guessOf(sampleReading({ speech: "" }))).toBe("");
    expect(guessOf(sampleReading({ speech: null }))).toBe(""); // the engine has no words at all
    expect(guessOf(sampleReading({ speech: "seven times two" }))).toBe("seven times two");
  });
});
