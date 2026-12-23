// Question 16, New York State 2023 Grade 3 Mathematics Test, Session 1, page 8 of the test (PDF page 9).
// Checked by the planner on the official released file (docs/AUTOPLAN.md section 5).

export const Q16_SOURCE = "New York State 2023 Grade 3 math test, Session 1, question 16";

// What the PDF stores today, in its own order, word for word (AUTOPLAN section 5).
// The groups are the file's separate text runs; the "|" separators in AUTOPLAN are not words and are not spoken.
export const TODAY_GROUPS = ["Which fraction is equivalent to", "A B C D", "2 1 2 2 4 1 4 2", "4? 4"];

// What the fixed file says: the words in order, from the tag tree engine.fix writes for this page
// (engine/dev/reading_order on the fixed page: "Which fraction is equivalent to" + Formula "four fourths", "?", "A" + Formula "two over one", ...).
// Teacher style (docs/CONTRACTS.md "Spoken style"): 4/4 "four fourths", 2/2 "two halves", 4/2 "four halves"; a bottom of 1 keeps "over".
export const FIXED_GROUPS = [
  "Which fraction is equivalent to four fourths?",
  "A, two over one.",
  "B, two halves.",
  "C, four over one.",
  "D, four halves.",
];

export const CHOICES: { letter: string; n: number; d: number; words: string }[] = [
  { letter: "A", n: 2, d: 1, words: "two over one" },
  { letter: "B", n: 2, d: 2, words: "two halves" },
  { letter: "C", n: 4, d: 1, words: "four over one" },
  { letter: "D", n: 4, d: 2, words: "four halves" },
];
