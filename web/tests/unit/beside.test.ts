import { describe, expect, it } from "vitest";
import { besideMath, clearBeside, placeStyle, viewOf } from "@/components/player/beside";
import { CAMERA_REST, type Box } from "@/components/player/pages";

const box = (left: number, top: number, width: number, height: number): Box => ({ left, top, width, height });
const FULL_VIEW = { left: 0, right: 100 };

describe("words beside the math stay inside the frame", () => {
  it("go right of the math when they fit there", () => {
    const at = besideMath(box(20, 40, 6, 4), 15, FULL_VIEW, 2);
    expect(at).toEqual({ side: "right", x: 28, maxWidth: null });
  });

  it("move to the left of math near the right edge, ending a gap before it", () => {
    const at = besideMath(box(80, 40, 6, 4), 20, FULL_VIEW, 2);
    expect(at.side).toBe("left");
    expect(at.x).toBe(78);
    expect(at.maxWidth).toBeNull();
  });

  it("wrap on the roomier side when they fit nowhere on one line", () => {
    const at = besideMath(box(30, 40, 10, 4), 70, FULL_VIEW, 2);
    expect(at.side).toBe("right");
    expect(at.maxWidth).toBeCloseTo(58);
  });

  it("go under the math when both sides are too thin to wrap into", () => {
    const at = besideMath(box(10, 40, 80, 4), 40, FULL_VIEW, 2);
    expect(at.side).toBe("below");
    expect(at.x).toBe(10);
    // and never start so far right that they run past the frame
    const late = besideMath(box(70, 40, 25, 4), 40, { left: 0, right: 96 }, 2);
    expect(late.side).toBe("left");
    const under = besideMath(box(5, 40, 90, 4), 40, { left: 0, right: 96 }, 2);
    expect(under.x + 40).toBeLessThanOrEqual(96);
  });

  it("measure against the cropped part of the page, not the whole sheet", () => {
    // the frame shows 10%..70% of the sheet: math ending at 60% has 10% of room on its right, not 40%
    const view = viewOf(box(10, 0, 60, 100), CAMERA_REST);
    expect(view.right).toBeLessThan(70);
    expect(view.left).toBeGreaterThan(10);
    const at = besideMath(box(52, 40, 8, 4), 14, view, 2.4);
    expect(at.side).toBe("left");
  });

  it("shrink the view when the camera zooms in", () => {
    // zoomed 2x onto the right half of the frame
    const view = viewOf(null, { x: -100, y: 0, s: 2 });
    expect(view.left).toBeGreaterThan(49);
    expect(view.right).toBeLessThan(100);
    expect(view.right).toBeGreaterThan(98);
  });

  it("write left placements from the right edge, so they end beside the math", () => {
    const style = placeStyle({ side: "left", x: 78, maxWidth: null }, box(80, 40, 6, 4));
    expect(style.right).toBe("22%");
    expect(style.top).toBe("42%");
    const wrapped = placeStyle({ side: "right", x: 40, maxWidth: 30 }, box(30, 40, 8, 4));
    expect(wrapped).toMatchObject({ left: "40%", maxWidth: "30%", whiteSpace: "normal" });
    expect(placeStyle({ side: "below", x: 10, maxWidth: null }, box(10, 40, 80, 4)).top).toBe("44%");
  });

  it("go over the math when under it would run past the bottom of the frame", () => {
    const view = { left: 0, right: 100, top: 0, bottom: 100 };
    expect(besideMath(box(10, 93, 80, 4), 40, view, 2, 5).side).toBe("above");
    expect(besideMath(box(10, 40, 80, 4), 40, view, 2, 5).side).toBe("below");
  });

  it("let a long piece with no spaces break when the words wrap", () => {
    const at = besideMath(box(30, 40, 10, 4), 70, FULL_VIEW, 2);
    expect(placeStyle(at, box(30, 40, 10, 4))).toMatchObject({ whiteSpace: "normal", overflowWrap: "anywhere" });
  });

  it("know the top and bottom of what a zoomed camera shows", () => {
    const v = viewOf(null, { x: -50, y: -100, s: 2 });
    expect(v.top).toBeGreaterThan(50);
    expect(v.bottom).toBeLessThan(100);
  });
});

describe("words on the paper never cover print", () => {
  const math = box(40, 40, 6, 4);
  const big = { width: 20, height: 9 };
  const slim = { width: 16, height: 4 };

  it("take the biggest size that is clear, on the right first", () => {
    expect(clearBeside(math, [big, slim], [math], FULL_VIEW, 2)).toEqual({ size: 0, place: { side: "right", x: 48, maxWidth: null } });
  });

  it("get smaller when the big size would reach the row above", () => {
    const above = box(10, 35.5, 80, 3.5);
    expect(clearBeside(math, [big, slim], [above], FULL_VIEW, 2)?.size).toBe(1);
  });

  it("go left when the right side is taken, by another row or by the math's own line", () => {
    for (const taken of [box(47, 45, 40, 3), box(47, 40.5, 40, 3)])
      expect(clearBeside(math, [big], [taken], FULL_VIEW, 2)?.place).toEqual({ side: "left", x: 38, maxWidth: null });
  });

  it("hang over the math in the middle of a line, or under it when the row above is close", () => {
    const line = [box(5, 40.5, 34, 3), box(47, 40.5, 2, 3)]; // "Which fraction is equivalent to" 4/4 "?"
    expect(clearBeside(math, [slim], line, FULL_VIEW, 2)?.place).toEqual({ side: "above", x: 30, maxWidth: null });
    expect(clearBeside(math, [slim], [...line, box(0, 35, 100, 3)], FULL_VIEW, 2)?.place.side).toBe("below");
    // at the left edge they start further right, so they stay whole in the frame
    expect(clearBeside(math, [slim], line, { left: 33, right: 60 }, 2)?.place).toEqual({ side: "above", x: 33, maxWidth: null });
  });

  it("hold still over the math, zoomed in or not", () => {
    const late = box(80, 40, 6, 4);
    const line = [box(5, 40.5, 74, 3), box(87, 40.5, 2, 3)];
    for (const view of [FULL_VIEW, { left: 20, right: 90 }])
      expect(clearBeside(late, [slim], line, view, 2)?.place).toEqual({ side: "above", x: 70, maxWidth: null });
  });

  it("never jump past a mark that follows the math, however much room is behind it", () => {
    const line = [box(5, 40.5, 34, 3), box(46.5, 40.5, 1, 3)];
    expect(clearBeside(math, [slim], line, FULL_VIEW, 2)?.place.side).toBe("above");
  });

  it("do not mistake the math's own marks for print in the way", () => {
    expect(clearBeside(math, [big], [box(41, 40.2, 4, 1.8), box(41, 42, 4, 1.8)], FULL_VIEW, 2)?.place.side).toBe("right");
  });

  it("keep off a line the PDF stores as one piece with the math in the middle of it", () => {
    for (const whole of [box(5, 40.5, 90, 3), box(5, 40.5, 41, 3), box(40, 40.5, 40, 3)]) {
      const at = clearBeside(math, [big, slim], [whole], FULL_VIEW, 2)!;
      const [left, right] = at.place.side === "left" ? [at.place.x - 20, at.place.x] : [at.place.x, at.place.x + 20];
      const beside = at.place.side === "left" || at.place.side === "right";
      expect(beside && left < whole.left + whole.width && right > whole.left, `${at.place.side} of a line at ${whole.left}`).toBe(false);
    }
    expect(clearBeside(math, [slim], [box(5, 40.5, 90, 3)], FULL_VIEW, 2)?.place.side).toBe("above");
  });

  it("stay whole at the top and bottom of the frame, smaller when they have to be", () => {
    const view = { left: 0, right: 100, top: 1, bottom: 100 };
    expect(clearBeside(box(40, 1.5, 6, 4), [big, slim], [], view, 2)?.size).toBe(1);
    expect(clearBeside(box(40, 95, 6, 4), [big, slim], [], view, 2)?.size).toBe(1);
  });

  it("stay off the paper when nothing is clear or nothing fits the frame", () => {
    const rows = [box(0, 36, 100, 3), box(0, 45, 100, 3)];
    expect(clearBeside(math, [big], rows, FULL_VIEW, 2)).toBeNull();
    expect(clearBeside(math, [{ width: 120, height: 4 }], [], FULL_VIEW, 2)).toBeNull();
  });
});
