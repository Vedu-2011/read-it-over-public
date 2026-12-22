import { describe, expect, test } from "vitest";
import { phraseIndex, toWords, wordAt } from "@/lib/words";
import { FIXED_GROUPS, TODAY_GROUPS } from "@/lib/q16";

describe("toWords", () => {
  test("joins groups with one space and keeps character offsets", () => {
    const { text, words } = toWords(["Which fraction", "4? 4"]);
    expect(text).toBe("Which fraction 4? 4");
    expect(words.map((w) => text.slice(w.start, w.end))).toEqual(["Which", "fraction", "4?", "4"]);
    expect(words.map((w) => w.group)).toEqual([0, 0, 1, 1]);
  });

  test("today's text is the file's stored text, word for word", () => {
    expect(toWords(TODAY_GROUPS).text).toBe("Which fraction is equivalent to A B C D 2 1 2 2 4 1 4 2 4? 4");
  });
});

describe("wordAt", () => {
  test("maps a speech boundary character index to the word it falls in", () => {
    const { words } = toWords(["one two three"]);
    expect(wordAt(words, 0)).toBe(0);
    expect(wordAt(words, 5)).toBe(1);
    expect(wordAt(words, 12)).toBe(2);
  });
});

describe("phraseIndex", () => {
  test("finds 'four over four' in the fixed reading, ignoring punctuation", () => {
    const { words } = toWords(FIXED_GROUPS);
    const i = phraseIndex(words, "four over four");
    expect(i).toBeGreaterThan(0);
    expect(words[i + 1].text).toBe("over");
  });

  test("returns -1 when the phrase is missing", () => {
    expect(phraseIndex(toWords(TODAY_GROUPS).words, "four over four")).toBe(-1);
  });
});
