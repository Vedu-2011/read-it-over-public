import { FOUND } from "@/lib/q16-scene";
import { FILE_WORDS } from "@/lib/q16-order";
import { MathFrac } from "@/components/MathFrac";

/* Question 16 three times, in the same seven rows (label, question, A to D, one line under it), so the eye can match
   them across: as printed, as the file stores it, and as the fixed file has it. All of it is real text. */

const [STEM, ...CHOICES] = FOUND;
/** The stored words: seven words and numbers of the question, then three for each choice (its letter and two numbers). */
const LETTER_AT = CHOICES.map((c) => FILE_WORDS.indexOf(c.choice!));
const STEM_WORDS = FILE_WORDS.slice(0, LETTER_AT[0]);
const LOOSE_FROM = STEM_WORDS.indexOf("?");

/** As printed: the fractions are stacked, the way a person sees them. */
export function SeenPanel() {
  return (
    <div className="qp qp-seen" role="group" aria-labelledby="qp-seen">
      <h3 id="qp-seen" className="qp-band qp-label">What you see</h3>
      <p className="qp-band qp-stem"><span>Which fraction is equivalent to <MathFrac n={STEM.n} d={STEM.d} /> ?</span></p>
      <ul className="qp-list" role="list">
        {CHOICES.map((c) => <li key={c.choice} className="qp-band qp-row"><b>{c.choice}</b> <MathFrac n={c.n} d={c.d} /></li>)}
      </ul>
      <p className="qp-band qp-note">From New York&rsquo;s 2023 grade 3 test.</p>
    </div>
  );
}

/** As stored (docs/evidence/reading-order-p9-before.txt). `now` = the stored word the voice is on, or null. */
export function FilePanel({ now }: { now: number | null }) {
  const word = (i: number) => <span key={i} data-on={now === i} className={FILE_WORDS[i] === "?" || /\d/.test(FILE_WORDS[i]) ? "is-loose" : ""}>{FILE_WORDS[i]}</span>;
  return (
    <div className="qp qp-file" role="group" aria-labelledby="qp-file">
      <h3 id="qp-file" className="qp-band qp-label">What the PDF gives a screen reader</h3>
      <p className="qp-band qp-stem">
        <span>{STEM_WORDS.map((w, i) => (
          <span key={i} className={i >= LOOSE_FROM ? "qp-far" : ""}>{word(i)} </span>
        ))}</span>
      </p>
      <ul className="qp-list" role="list">
        {CHOICES.map((c, k) => {
          const at = LETTER_AT[k];
          return <li key={c.choice} className="qp-band qp-row"><b data-on={now === at}>{c.choice}</b> <span className="qp-loose">{word(at + 1)} {word(at + 2)}</span></li>;
        })}
      </ul>
      <p className="qp-band qp-note">The fractions are gone. Just loose numbers.</p>
    </div>
  );
}

/** As fixed. `lit` = the fraction the voice is on: 0 = the question's, 1 to 4 = A to D, -1 = none. */
export function FixedPanel({ lit }: { lit: number }) {
  return (
    <div className="qp qp-fixed" role="group" aria-labelledby="qp-fixed">
      <h3 id="qp-fixed" className="qp-band qp-label">After Read It Over</h3>
      <p className="qp-band qp-stem"><span>Which fraction is equivalent to <span className="qp-words" data-on={lit === 0}>{STEM.words}</span>?</span></p>
      <ul className="qp-list" role="list">
        {CHOICES.map((c, k) => <li key={c.choice} className="qp-band qp-row"><b>{c.choice}</b> <span className="qp-words" data-on={lit === k + 1}>{c.words}</span></li>)}
      </ul>
      <p className="qp-band qp-note">Now every fraction is in the PDF as words.</p>
    </div>
  );
}
