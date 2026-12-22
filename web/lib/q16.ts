// Question 16, New York State 2023 Grade 3 Mathematics Test, Session 1, page 8 of the test (PDF page 9).
// Checked by the planner on the official released file (docs/AUTOPLAN.md section 5).

export const Q16_SOURCE = "New York State 2023 Grade 3 math test, Session 1, question 16";

// What the PDF stores today, in its own order, word for word (AUTOPLAN section 5).
// The groups are the file's separate text runs; the "|" separators in AUTOPLAN are not words and are not spoken.
export const TODAY_GROUPS = ["Which fraction is equivalent to", "A B C D", "2 1 2 2 4 1 4 2", "4? 4"];

// What the fixed file says: the words in order, from the tag tree engine.fix writes for this page
// (engine/dev/reading_order on the fixed page: "Which fraction is equivalent to" + Formula "four over four", "?", "A" + Formula "two over one", ...).
export const FIXED_GROUPS = [
  "Which fraction is equivalent to four over four?",
  "A, two over one.",
  "B, two over two.",
  "C, four over one.",
  "D, four over two.",
];

export const CHOICES: { letter: string; n: number; d: number; words: string }[] = [
  { letter: "A", n: 2, d: 1, words: "two over one" },
  { letter: "B", n: 2, d: 2, words: "two over two" },
  { letter: "C", n: 4, d: 1, words: "four over one" },
  { letter: "D", n: 4, d: 2, words: "four over two" },
];
