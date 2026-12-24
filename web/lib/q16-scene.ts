import marksData from "./q16-marks.json";

/** Question 16 (NY 2023 grade 3, page 9) laid out in crop pixels. Every position below is in that space,
 *  so the scene can be drawn at any size by turning these into percentages of the crop. */
export const CROP_W = marksData.size[0];
export const CROP_H = marksData.size[1];

export interface Mark {
  id: string;
  text: string;
  order: number;
  box: [number, number, number, number];
}

export const MARKS: Mark[] = marksData.marks.map((m) => ({ ...m, box: m.box as [number, number, number, number] }));

export const pct = (v: number, of: number) => `${((v / of) * 100).toFixed(3)}%`;

/** Where each mark sits when the marks line up in the file's stored order: two rows, centered, in crop px.
 *  Returns the shift (dx, dy) from the mark's home spot. */
export function lineTargets(): Record<string, { dx: number; dy: number }> {
  const ordered = [...MARKS].sort((a, b) => a.order - b.order);
  const rows: { ids: Mark[]; cy: number; gap: number }[] = [
    { ids: ordered.slice(0, 4), cy: 330, gap: 34 },
    { ids: ordered.slice(4), cy: 540, gap: 30 },
  ];
  const out: Record<string, { dx: number; dy: number }> = {};
  for (const row of rows) {
    const widths = row.ids.map((m) => m.box[2] - m.box[0]);
    const extra = (m: Mark, i: number) => (i > 0 && /^[A-D]$/.test(m.id) ? 34 : 0); // a little air before each choice letter
    const total = widths.reduce((s, w) => s + w, 0) + row.gap * (row.ids.length - 1) + row.ids.reduce((s, m, i) => s + extra(m, i), 0);
    let x = (CROP_W - total) / 2;
    row.ids.forEach((m, i) => {
      x += extra(m, i);
      const h = m.box[3] - m.box[1];
      out[m.id] = { dx: x - m.box[0], dy: row.cy - h / 2 - m.box[1] };
      x += widths[i] + row.gap;
    });
  }
  return out;
}

/** The five fractions the engine found on this page (python -m engine read), with the words it wrote,
 *  converted to crop px. Label spots sit beside each fraction. */
export interface Found {
  words: string;
  box: [number, number, number, number];
  label: { x: number; y: number; align: "left" | "center" };
  n: string;
  d: string;
  choice?: string;
}

export const FOUND: Found[] = [
  { words: "four fourths", box: [1110, 14, 1180, 190], label: { x: 1145, y: 232, align: "center" }, n: "4", d: "4" },
  { words: "two over one", box: [240, 262, 306, 442], label: { x: 345, y: 352, align: "left" }, n: "2", d: "1", choice: "A" },
  { words: "two halves", box: [240, 487, 306, 664], label: { x: 345, y: 575, align: "left" }, n: "2", d: "2", choice: "B" },
  { words: "four over one", box: [240, 707, 306, 884], label: { x: 345, y: 795, align: "left" }, n: "4", d: "1", choice: "C" },
  { words: "four halves", box: [240, 928, 306, 1108], label: { x: 345, y: 1018, align: "left" }, n: "4", d: "2", choice: "D" },
];
