// The finish line's words, the same as the website's (web/components/player/Finish.tsx on branch fixpolish, where the
// "pages to check" wording was added). Kept word for word so the extension and the site never say different things.
import { pageList } from "./site/reading.js";

const KIND_WORD = { table: "a table", diagram: "a drawing", picture: "a picture" };

/** The pages a person still has to look at: pictures, pages I could not read, and drawings nobody has described. */
export function pagesToCheck(s) {
  return [...new Set([...s.picture, ...s.failed, ...s.drawings.map((d) => d.page)])].sort((a, b) => a - b);
}

/** One plain line that says what is done and what still needs a person. `check` = pages a person still has to look at. */
export function statement(found, left, pages = 1, check = 0, where = "now") {
  const people = check === 1 ? "One page still needs a person." : `${check} pages still need a person.`;
  if (found === 0) {
    if (check > 0) return `I found no math I could read. ${people}`;
    return pages > 1 ? "I found no math to read in this file." : "I found no math to read on this page.";
  }
  if (left > 0) {
    const math = left === 1 ? "One piece of math" : `${left} pieces of math`;
    if (check > 0) return `${math} and ${check === 1 ? "one page" : `${check} pages`} still need you.`;
    return left === 1 ? "One piece of math still needs you." : `${left} pieces of math still need you.`;
  }
  const done = where === "now" ? "is in words now" : `is in words ${where}`;
  const all = found === 2 ? "Both pieces of math" : `All ${found} pieces of math`;
  if (check > 0) return found === 1 ? `The one piece of math ${done}. ${people}` : `${all} ${done.replace("is", "are")}. ${people}`;
  return found === 1 ? `The one piece of math I found ${done}.` : `Every piece of math I found ${done}.`;
}

/** "a drawing, a drawing and a table" said once each: "2 drawings and a table" */
export function drawingWords(kinds) {
  const counts = new Map();
  for (const k of kinds) {
    const w = KIND_WORD[k] ?? "a drawing";
    counts.set(w, (counts.get(w) ?? 0) + 1);
  }
  const parts = [...counts].map(([w, n]) => (n === 1 ? w : `${n} ${w.slice(2)}s`));
  return parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

export const them = (n) => (n === 1 ? "it" : "them");

/** Where the drawings nobody has described are, in one line however many pages have them. */
export function drawingNote(ds) {
  const kinds = ds.flatMap((d) => d.kinds);
  return `${pageList(ds.map((d) => d.page))} ${ds.length === 1 ? "has" : "have"} ${drawingWords(kinds)} I did not read. A person needs to describe ${them(kinds.length)}.`;
}

const pieces = (n) => `${n} ${n === 1 ? "piece" : "pieces"} of math`;

/** One mark per page for the page map (web/components/player/PageMap.tsx): what I did there, and if a person is needed. */
export function pageMarks(pages, answers) {
  return pages.map((p, i) => {
    const at = (kind, n = 0) => ({ page: i + 1, kind, n });
    if (p.failed) return at("failed");
    const open = p.readings.filter((r) => r.status !== "ok" && !answers[r.id]).length;
    if (open) return at("needs", open);
    if (p.readings.length) return at("math", p.readings.length);
    return at(p.facts.picture ? "picture" : "none");
  });
}

export function markLabel(m) {
  const say = {
    math: `${pieces(m.n)} read`,
    needs: `${pieces(m.n)} ${m.n === 1 ? "needs" : "need"} you`,
    picture: "a picture",
    failed: "I could not read it",
    none: "no math found",
  };
  return `Page ${m.page}, ${say[m.kind]}`;
}

export const MAP_KEY = [
  ["math", "Math read"],
  ["needs", "Needs you"],
  ["picture", "Picture"],
  ["failed", "Couldn't read"],
  ["none", "No math found"],
];
