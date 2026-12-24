import { describe, expect, it } from "vitest";
import numbers from "@/data/evidence-numbers.json";
import { build } from "../../scripts/evidence-numbers.mjs";

/* The pages may only show numbers that the evidence files still say. When an evidence file is made again and a number moves,
   this fails: run `node web/scripts/evidence-numbers.mjs` and read the sentences around the moved numbers again. */
describe("numbers on the pages match the evidence files", () => {
  const now = build();
  const groups = Object.keys(now).filter((k) => k !== "_source") as (keyof typeof numbers)[];
  it.each(groups)("%s", (group) => {
    expect(numbers[group]).toEqual(now[group]);
  });
  it("has nothing in it that the evidence does not give", () => {
    expect(Object.keys(numbers).sort()).toEqual(Object.keys(now).sort());
  });
  it("every number is a real count", () => {
    for (const group of groups) for (const n of Object.values(now[group])) expect(Number.isFinite(n)).toBe(true);
  });
});
