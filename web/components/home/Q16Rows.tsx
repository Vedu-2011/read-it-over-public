import type { CSSProperties } from "react";
import { MathFrac } from "@/components/MathFrac";
import { FILE_WORDS } from "@/lib/q16-order";
import { FOUND } from "@/lib/q16-scene";

/* Question 16 twice, in the same rows (label, question, A to D), so the eye can match them across: as printed, and as the
   file has it, before and after the fix. All of it is real text. */

const [STEM, ...CHOICES] = FOUND;
/** The stored words: seven words and numbers of the question, then three for each choice (its letter and two numbers). */
const LETTER_AT = CHOICES.map((c) => FILE_WORDS.indexOf(c.choice!));
const LOOSE_FROM = FILE_WORDS.indexOf("?");

/** As printed: the fractions are stacked, the way a person sees them. */
export function SeenPanel() {
  return (
    <div className="card see" role="group" aria-labelledby="see-label">
      <h3 id="see-label" className="lab">What you see</h3>
      <p className="row top"><span>Which fraction is equivalent to <span className="whole"><span className="fr"><MathFrac n={STEM.n} d={STEM.d} /></span> ?</span></span></p>
      <ul role="list">
        {CHOICES.map((c) => <li key={c.choice} className="row"><b>{c.choice}</b> <span className="fr"><MathFrac n={c.n} d={c.d} /></span></li>)}
      </ul>
    </div>
  );
}

/** One place where loose numbers lie before the fix (docs/evidence/reading-order-p9-before.txt), and the words after it.
 *  Only the one that shows is there for a screen reader. `now` = the stored word the voice is on; `lit` = the voice is on the words. */
function Slot({ from, to, words, fixed, now, lit }: { from: number; to: number; words: string; fixed: boolean; now: number | null; lit: boolean }) {
  return (
    <span className="slot">
      <span className="tiles" aria-hidden={fixed}>
        {FILE_WORDS.slice(from, to).map((w, i) => <b key={i} data-on={now === from + i} style={{ "--i": i } as CSSProperties}>{w}</b>)}
      </span>
      <span className="word" aria-hidden={!fixed} data-on={lit}>{words}</span>
    </span>
  );
}

/** `now` = the stored word the voice is on, or null. `lit` = the fraction it is on: 0 = the question's, 1 to 4 = A to D, -1 = none. */
export function FilePanel({ fixed, now, lit }: { fixed: boolean; now: number | null; lit: number }) {
  return (
    <div className="card got" role="group" aria-labelledby="got-label">
      <h3 id="got-label" className="lab">{fixed ? "After the fix" : "What the PDF gives a screen reader"}</h3>
      <p className="row top">
        <span>{FILE_WORDS.slice(0, LOOSE_FROM).map((w, i) => <span key={i}><span data-on={now === i}>{w}</span> </span>)}</span>
        <Slot from={LOOSE_FROM} to={LETTER_AT[0]} words={`${STEM.words}?`} fixed={fixed} now={now} lit={lit === 0} />
      </p>
      <ul role="list">
        {CHOICES.map((c, k) => (
          <li key={c.choice} className="row">
            <b><span data-on={now === LETTER_AT[k]}>{c.choice}</span></b> <Slot from={LETTER_AT[k] + 1} to={LETTER_AT[k] + 3} words={c.words} fixed={fixed} now={now} lit={lit === k + 1} />
          </li>
        ))}
      </ul>
    </div>
  );
}
