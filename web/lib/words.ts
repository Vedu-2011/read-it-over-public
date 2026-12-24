// Splits text into words with their character offsets, so a speech "boundary" event (charIndex) maps to a word.
export interface Word {
  text: string;
  start: number;
  end: number;
  group: number;
}

export function toWords(groups: string[]): { text: string; words: Word[] } {
  const words: Word[] = [];
  let text = "";
  groups.forEach((g, gi) => {
    if (text) text += " ";
    const base = text.length;
    const re = /\S+/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(g))) words.push({ text: m[0], start: base + m.index, end: base + m.index + m[0].length, group: gi });
    text += g;
  });
  return { text, words };
}

export function wordAt(words: Word[], charIndex: number): number {
  for (let i = words.length - 1; i >= 0; i--) if (charIndex >= words[i].start) return i;
  return 0;
}

// Index of the first word of a phrase (case and punctuation ignored), or -1.
export function phraseIndex(words: Word[], phrase: string): number {
  const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
  const target = phrase.split(/\s+/).map(norm);
  for (let i = 0; i + target.length <= words.length; i++) {
    if (target.every((t, k) => norm(words[i + k].text) === t)) return i;
  }
  return -1;
}
