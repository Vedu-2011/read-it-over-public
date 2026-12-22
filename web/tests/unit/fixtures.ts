import type { Reading } from "@/lib/types";

// SAMPLE readings for tests only. Not real engine output.
export function sampleReading(over: Partial<Reading> = {}): Reading {
  return {
    doc: "sample",
    page: 1,
    id: "p1-e1",
    bbox: [100, 500, 110, 520],
    glyphs: [],
    tree: {},
    speech: "four over four",
    mathml: '<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mn>4</mn><mn>4</mn></mfrac></math>',
    status: "ok",
    why: null,
    confidence: 0.9,
    ...over,
  };
}
