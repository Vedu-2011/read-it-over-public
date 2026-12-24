import numbers from "@/data/evidence-numbers.json";
import { More } from "./More";

/* The honest comparison with plain Claude. The counts come from docs/evidence/plain-ai.json
   (engine.dev.plain_ai, one run, practice pages only) through data/evidence-numbers.json, which a unit test checks. */

const N = numbers.plainClaude;
const FIRST = numbers.firstLook;
const KEYED_TOTAL = N.total;
const KEYED = [
  { who: "Claude (an AI model), from a picture of the page", n: N.picture, note: "Its two misses are labels the publisher worded oddly (“A equals I w”), so it really got all 108." },
  { who: "Claude, from the text the file stores", n: N.text, note: "Its three real misses are on New York Grade 3, Question 16: it read 2/1 as “one half” and did not say it was unsure." },
  { who: "Read It Over", n: N.mine, note: "All 18 misses are on one formula sheet whose text is hidden.", mine: true },
];
const AGREE_TOTAL = N.agreeTotal;
const AGREE = [
  { who: "Claude, from the picture", n: N.agreePicture },
  { who: "Claude, from the stored text", n: N.agreeText },
];

export function PlainClaude() {
  return (
    <>
      <p className="how-big">It runs free in your browser. When a check fails, it says &ldquo;Can&rsquo;t tell&rdquo;.</p>

      <h3 className="vs-title">Found and read right, on practice pages with an answer key. Other wording for the same math counts.</h3>
      <ul className="vs" role="list" data-testid="plain-ai">
        {KEYED.map((r) => (
          <li key={r.who} className={r.mine ? "vs-row is-mine" : "vs-row"}>
            <span className="vs-bar" aria-hidden="true" style={{ width: `${(r.n / KEYED_TOTAL) * 100}%` }} />
            <p className="vs-n tnum">
              {r.n} <span>of {KEYED_TOTAL}</span>
            </p>
            <p className="vs-who">{r.who}</p>
          </li>
        ))}
      </ul>
      <div className="how-foot">
      <p className="how-quiet">
        These are practice pages. I also used them to fix my app&rsquo;s mistakes, so the numbers favor my app.
        On {FIRST.files} worksheets it had never seen, it found only {FIRST.found} of {FIRST.of} (<a href="#first-look">how that went</a>).{" "}
        <span data-testid="final-slot">The final test, on files my app has never run on, is not run yet. I run it once, at the end.</span>
      </p>

      <More about="the comparison with Claude">
        <p>
          I gave plain Claude (Claude Opus 5.6, one request per page) the same practice pages two ways: a picture of the page, and the text
          the file stores. It was told how to word fractions, powers and brackets, so it lost nothing for wording.
        </p>
        <ul>
          {KEYED.map((r) => <li key={r.who}><b>{r.who}:</b> {r.n} of {KEYED_TOTAL}. {r.note}</li>)}
        </ul>
        <p>
          This count is looser than the strict one under &ldquo;Rules or a model?&rdquo; in the notes below: a label counts as found when it matches an answer
          exactly, or its words appear as whole words inside one of that reader&rsquo;s longer answers for the same page. All three readers were scored the same way.
        </p>
        <h4>New York 2023, grades 4 to 8 (no answer key)</h4>
        <p>
          Read It Over gave {AGREE_TOTAL} confident readings there. Claude, from the picture, said the same thing on{" "}
          <b className="tnum">{AGREE[0].n} of {AGREE_TOTAL}</b>. The other one is an answer line: mine says &ldquo;x equals blank&rdquo;, and Claude wrote only &ldquo;x equals&rdquo;. From the stored text it agreed on <b className="tnum">{AGREE[1].n} of {AGREE_TOTAL}</b>,
          mostly because the file stores some letters broken (see below). Two readers agreeing is good evidence, not proof: they could share a
          mistake.
        </p>
        <h4>Where Claude does better</h4>
        <p>
          From the pictures, Claude listed {N.pictureItems} items on those five tests, and {N.onlyPicture} of them have no match in my list. Many are single letters or point
          names, which I leave out on purpose, and three are square roots we both read but word differently. The real misses are mostly fractions and inequalities:
        </p>
        <ul>
          <li>on pages that are one big picture with no text (19 of the 198 pages in the six tests)</li>
          <li>inside drawn tables and diagrams</li>
        </ul>
        <p>
          So Claude finds more math. What Read It Over adds is that it runs inside your browser for free, nothing leaves your computer, it writes the
          words into the PDF itself, and it says &ldquo;Can&rsquo;t tell&rdquo; when a check fails. Asking Claude about these pages cost ${N.dollars}.
        </p>
      </More>
      </div>
    </>
  );
}
