import { describe, expect, it } from "vitest";
import { besideMath, placeStyle, viewOf } from "@/components/player/beside";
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
