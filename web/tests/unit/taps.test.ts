import { describe, expect, it } from "vitest";
import { MIN_TAP_PX, nearestTap, spreadTaps, type Box } from "@/components/player/pages";

// a sheet 100 by 100 px, so a percent is a px
const box = (left: number, top: number, width: number, height: number): Box => ({ left, top, width, height });
const area = (b: Box, n: { x: number; y: number }) => {
  const w = Math.max(b.width, MIN_TAP_PX);
  const h = Math.max(b.height, MIN_TAP_PX);
  const x = b.left + b.width / 2 + n.x - w / 2;
  const y = b.top + b.height / 2 + n.y - h / 2;
  return { x0: x, y0: y, x1: x + w, y1: y + h };
};

describe("tap areas on a phone", () => {
  it("four answer choices 22 px apart end up side by side, not on each other", () => {
    const boxes = [0, 1, 2, 3].map((k) => box(20, 5 + 22.2 * k, 40, 14));
    const areas = spreadTaps(boxes, 100, 100).nudges.map((n, k) => area(boxes[k], n));
    for (let k = 1; k < areas.length; k++) expect(areas[k].y0).toBeGreaterThanOrEqual(areas[k - 1].y1);
    // and a tap on the middle of the marks still lands on its own area
    areas.forEach((a, k) => {
      const middle = boxes[k].top + boxes[k].height / 2;
      expect(middle - a.y0).toBeGreaterThanOrEqual(4);
      expect(a.y1 - middle).toBeGreaterThanOrEqual(4);
    });
  });

  it("keeps every area inside the part of the page that shows", () => {
    const boxes = [box(20, 1, 40, 10), box(20, 26, 40, 10)];
    const [a, b] = spreadTaps(boxes, 100, 100).nudges.map((n, k) => area(boxes[k], n));
    expect(a.y0).toBeGreaterThanOrEqual(0);
    expect(b.y0).toBeGreaterThanOrEqual(a.y1);
  });

  it("leaves areas alone when they have room", () => {
    expect(spreadTaps([box(10, 10, 30, 10), box(10, 60, 30, 10)], 100, 100)).toEqual({ nudges: [{ x: 0, y: 0 }, { x: 0, y: 0 }], crowded: false });
  });

  it("says so when the print is too tight for 24 px areas", () => {
    const rows = [0, 1, 2, 3, 4].map((k) => box(20, 10 + 15 * k, 40, 11));
    expect(spreadTaps(rows, 100, 100).crowded).toBe(true);
    expect(spreadTaps(rows, 300, 300).crowded).toBe(false);
  });

  it("a tap on a crowded page picks the nearest math, and a tap on empty paper picks none", () => {
    const rows = [box(20, 10, 40, 11), box(20, 25, 40, 11)];
    expect(nearestTap(rows, 30, 15, 100, 100)).toBe(0);
    expect(nearestTap(rows, 30, 24, 100, 100)).toBe(1);
    expect(nearestTap(rows, 90, 90, 100, 100)).toBe(-1);
  });

  it("where two boxes lie on each other, the one whose middle is nearer wins", () => {
    const rows = [box(20, 10, 40, 20), box(20, 22, 40, 20)];
    expect(nearestTap(rows, 40, 24, 100, 100)).toBe(0);
    expect(nearestTap(rows, 40, 28, 100, 100)).toBe(1);
  });
});
