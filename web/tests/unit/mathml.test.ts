import { describe, expect, test } from "vitest";
import { safeMathml } from "@/lib/mathml";

describe("safeMathml", () => {
  test("keeps a plain fraction", () => {
    const out = safeMathml('<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mn>4</mn><mn>4</mn></mfrac></math>');
    expect(out).toContain("<mfrac>");
  });

  test("rejects a script tag inside math", () => {
    expect(safeMathml("<math><mn>1</mn><script>alert(1)</script></math>")).toBeNull();
  });

  test("rejects event handler attributes", () => {
    expect(safeMathml('<math><mn onclick="x()">1</mn></math>')).toBeNull();
  });

  test("rejects empty or missing input", () => {
    expect(safeMathml("")).toBeNull();
    expect(safeMathml(null)).toBeNull();
  });
});
