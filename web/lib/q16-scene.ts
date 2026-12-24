/** Question 16 (NY 2023 grade 3, page 9): the five fractions the engine found on the page (python -m engine read), with the words it wrote. */
export interface Found { words: string; n: string; d: string; choice?: string }

export const FOUND: Found[] = [
  { words: "four fourths", n: "4", d: "4" },
  { words: "two over one", n: "2", d: "1", choice: "A" },
  { words: "two halves", n: "2", d: "2", choice: "B" },
  { words: "four over one", n: "4", d: "1", choice: "C" },
  { words: "four halves", n: "4", d: "2", choice: "D" },
];
