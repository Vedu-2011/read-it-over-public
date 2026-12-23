import { More } from "./More";

/* The honest comparison with plain Claude. Every number here is copied from docs/evidence/PLAIN-AI.md
   (engine.dev.plain_ai, one run, practice pages only). Change them only when that file changes. */

const KEYED_TOTAL = 108;
const KEYED = [
  { who: "Claude, from a picture of the page", n: 106, note: "Its two misses are labels the publisher worded oddly (“A equals I w”), so it really got all 108." },
  { who: "Claude, from the text the file stores", n: 103, note: "Its three real misses are on New York Grade 3, Question 16: it read 2/1 as “one half” and did not say it was unsure." },
  { who: "Read It Over", n: 90, note: "All 18 misses are on one formula sheet whose text is hidden.", mine: true },
];
const AGREE_TOTAL = 150;
const AGREE = [
  { who: "Claude, from the picture", n: 150 },
  { who: "Claude, from the stored text", n: 104 },
];

export function PlainClaude() {
  return (
    <>
      <p className="how-big">Claude reads more. Mine runs free in your browser, writes the words into the PDF, and says &ldquo;Can&rsquo;t tell&rdquo; instead of guessing.</p>

      <h3 className="vs-title">Found and read right, on the pages with an answer key</h3>
      <ul className="vs" data-testid="plain-ai">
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
      <p className="how-quiet">
        These are practice pages. I also used them to fix my app&rsquo;s mistakes, so the numbers favour my app. The test files I set aside
        were not used.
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
          This count is looser than the strict one under &ldquo;Rules or a model&rdquo; below: a label counts as found when it matches an answer
          exactly, or its words appear as whole words inside one of that reader&rsquo;s longer answers for the same page. All three readers were scored the same way.
        </p>
        <h4>New York 2023, grades 4 to 8 (no answer key)</h4>
        <p>
          Read It Over gave {AGREE_TOTAL} confident readings there. Claude, from the picture, said the same thing on{" "}
          <b className="tnum">{AGREE[0].n} of {AGREE_TOTAL}</b>. From the stored text it agreed on <b className="tnum">{AGREE[1].n} of {AGREE_TOTAL}</b>,
          mostly because the file stores some letters broken (see below). Two readers agreeing is good evidence, not proof: they could share a
          mistake.
        </p>
        <h4>Where Claude does better</h4>
        <p>
          From the pictures, Claude listed 341 items on those five tests, and 193 of them are not in my list. Many are single letters or point
          names, which I leave out on purpose. The real misses are fractions, inequalities and roots:
        </p>
        <ul>
          <li>on pages that are one big picture with no text (19 of the 198 pages in the six tests)</li>
          <li>inside drawn tables and diagrams</li>
          <li>three square roots my app marks &ldquo;Can&rsquo;t tell&rdquo;</li>
        </ul>
        <p>
          So Claude reads more. What Read It Over adds is that it runs inside your browser for free, nothing leaves your computer, it writes the
          words into the PDF itself, and it says &ldquo;Can&rsquo;t tell&rdquo; instead of guessing. Asking Claude about these pages cost $3.95.
        </p>
      </More>

      <div className="final-slot" data-testid="final-slot">
        <p className="final-label">Final test, on files I have not opened</p>
        <p className="final-empty">Not run yet. I run it once, at the end, and the number goes here.</p>
      </div>
    </>
  );
}
