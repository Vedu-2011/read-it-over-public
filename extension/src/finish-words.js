// The finish line's words, the same as the website's (web/components/player/Finish.tsx). The sentences are kept word for word.
// One thing only the site does: it also looks for math that is drawn, not typed, and says how many spots it can't read. The extension
// does not look for those, which is one reason its finish always says "I can miss some".
import { pageList } from "./site/reading.js";

const KIND_WORD = { table: "a table", diagram: "a drawing", picture: "a picture" };

/** The pages a person still has to look at: pictures, pages I could not read, and drawings nobody has described. */
export function pagesToCheck(s) {
  return [...new Set([...s.picture, ...s.failed, ...s.drawings.map((d) => d.page)])].sort((a, b) => a - b);
}

/** One plain line that says what is done and what still needs a person. `check` = pages a person still has to look at. */
export function statement(found, left, pages = 1, check = 0, where = "in the fixed PDF") {
  const people = `Check ${check === 1 ? "one page" : `${check} pages`} by hand.`;
  if (found === 0) {
    if (check > 0) return `I found no math I could read. ${people}`;
    return pages > 1 ? "I found no math to read in this file." : "I found no math to read on this page.";
  }
  if (left > 0) {
    const math = left === 1 ? "one piece of math" : `${left} pieces of math`;
    return `I can't tell ${math} yet.${check > 0 ? ` ${people}` : ""}`;
  }
  const done = `is in words ${where}`;
  const all = found === 2 ? "Both pieces of math" : `All ${found} pieces of math`;
  if (check > 0) return found === 1 ? `The one piece of math ${done}. ${people}` : `${all} ${done.replace("is", "are")}. ${people}`;
  return found === 1 ? `The one piece of math I found ${done}.` : `Every piece of math I found ${done}.`;
}

/** The big line in two sizes: what is done, then (smaller, on its own line) what still needs a person. */
export function splitSay(say) {
  const at = say.indexOf(". ");
  return at < 0 ? [say, ""] : [say.slice(0, at + 1), say.slice(at + 2)];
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
  return `${pageList(ds.map((d) => d.page))} ${ds.length === 1 ? "has" : "have"} ${drawingWords(kinds)} I did not read. Check ${them(kinds.length)} by hand.`;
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
    needs: `can't tell ${pieces(m.n)}`,
    picture: "a picture, check by hand",
    failed: "I could not read it, check by hand",
    none: "no math found",
  };
  return `Page ${m.page}, ${say[m.kind]}`;
}

/** The key under the map: a picture and a page I could not read look the same and ask for the same thing. */
export const MAP_KEY = [
  [["math"], "Math read"],
  [["needs"], "Can't tell"],
  [["picture", "failed"], "Check by hand"],
  [["none"], "None found"],
];
