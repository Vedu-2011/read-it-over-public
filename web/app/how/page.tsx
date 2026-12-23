import type { Metadata } from "next";
import results from "@/data/results.json";
import experts from "@/data/experts.json";
import { MathFrac } from "@/components/MathFrac";
import { ResultsTable, type ResultsData } from "@/components/ResultsTable";
import { ExpertNotes, type ExpertData } from "@/components/ExpertNotes";
import { HowStory } from "@/components/how/HowStory";
import { PlainClaude } from "@/components/how/PlainClaude";
import { MissingLetters } from "@/components/how/MissingLetters";
import { More } from "@/components/how/More";
import { Band } from "@/components/how/Band";
import { Note, Notes } from "@/components/how/Notes";
import { FixedSheet } from "@/components/home/FixedSheet";
import { HowEnd } from "@/components/how/HowEnd";
import numbers from "@/data/evidence-numbers.json";
import "./how.css";

export const metadata: Metadata = { title: "How it works" };

const CHECKS = [
  { short: "Every mark is used exactly once.", rest: "Nothing left over, nothing counted twice, and every fraction bar belongs to a fraction." },
  {
    short: "The math lands where the page put it.",
    rest: "The checker works out where each piece should sit (top number above the bar, a power raised and smaller) and compares that with where the marks really are.",
  },
  { short: "The words read back to the same math.", rest: "“four fourths” is turned back into a tree, and it has to match the tree it came from." },
];

const { common: COMMON, rulesOrModel: RM } = numbers;
const percent = (n: number, of: number) => `${Math.round((100 * n) / of)}%`;

const LIMITS = [
  { short: "Scanned pages.", rest: "If a page is a picture, there are no marks to read, and it says so." },
  { short: "Pages that already have tags.", rest: "They are left alone, so it won’t undo work someone already did." },
  { short: "Graphs, pictures and charts.", rest: "It reads math expressions, not images." },
  {
    short: "No screen reader tried yet.",
    rest: "The sound on the home page is your own browser’s computer voice reading the file’s text. I have not tried a screen reader on these files yet.",
  },
  {
    short: "Only the public practice PDFs.",
    rest: "States also make separate accessible editions of their live tests. This is about the public practice PDFs teachers download and hand out.",
  },
];

export default function HowPage() {
  return (
    <main id="main" className="how">
      <header className="how-top">
        <h1 className="how-h1">How one line of math gets read.</h1>
      </header>

      <section id="story" aria-labelledby="story-h">
        <h2 id="story-h" className="sr-only">One line from a real test</h2>
        <HowStory />
      </section>

      <Band id="private" title="Your PDF is never uploaded." look="peach" giant>
        <p className="how-big">The whole thing runs in Python inside your browser tab.</p>
        <div className="tab" aria-hidden="true"><div className="tab-in"><FixedSheet /></div></div>
      </Band>

      <Band id="claude" title={<><span>Claude finds more math from a picture.</span> <span className="vs-mine">This app puts the words into the file.</span></>} testId="vs-claude" look="paper">
        <PlainClaude />
      </Band>

      <Band id="letters" title="New York’s missing letters" testId="missing-letters" look="night">
        <MissingLetters />
      </Band>

      <Band id="say" title={<>Why it says<span className="sr-only"> “four fourths”</span></>} testId="why-fourths" look="peach">
        <p className="say-swap" aria-hidden="true"><s>four over four</s> <b>four fourths</b></p>
        <div className="how-foot">
          <p className="how-big">An expert told me to say fractions the way a teacher does, so I changed it.</p>
          <More about="why it says four fourths">
            <p>
              Massachusetts writes its test fractions with &ldquo;over&rdquo;, so I first had it say &ldquo;four over four&rdquo;. An expert
              told me to say fractions the way a teacher does, so I changed it to &ldquo;four fourths&rdquo;.
            </p>
            <p>
              Teachers who want the Massachusetts wording can pick &ldquo;four over four&rdquo; on the Fix page. Fractions like 2/1 or x/4
              still use &ldquo;over&rdquo;.
            </p>
          </More>
        </div>
      </Band>

      <Band id="cant" title="“Can’t tell”" look="cobalt" giant>
        <div className="how-foot">
          <p className="how-big">A wrong answer read out loud is worse than no answer. So it shows you the spot and asks.</p>
          <More about="can’t tell">
            <p>
              A wrong answer read out loud is worse than no answer. So when a check fails, Read It Over doesn&rsquo;t guess. It shows the
              teacher a picture of that spot and asks: type what it says, or leave it out. Nothing it isn&rsquo;t sure of goes into the file
              unless a person confirms it.
            </p>
            <p>
              For example, <MathFrac n="4" d="4" /> passes every check and is written as &ldquo;four fourths&rdquo;. A smudge, a symbol it
              doesn&rsquo;t know yet (like &pi; on a reference sheet), or a mark left over sends it to &ldquo;Can&rsquo;t tell&rdquo; instead.
            </p>
          </More>
        </div>
      </Band>

      <Notes>
        <Note id="limits" title="What it can’t do yet" short="Five things">
          <ul className="how-lines">
            {LIMITS.map((l) => <li key={l.short}>{l.short} <span>{l.rest}</span></li>)}
          </ul>
        </Note>

        <Note id="counted" title="How common is this?" short={`${COMMON.nyFlagged} of ${COMMON.nyFound}`}>
          <p>
            My detector found {COMMON.nyFound} math expressions in New York&rsquo;s six released 2023 tests (grades 3 to 8), and {COMMON.nyFlagged === COMMON.nyFound ? "all " : ""}{COMMON.nyFlagged} were stored out
            of order with no spoken label. In {COMMON.maFiles} Massachusetts test PDFs from 2021 to 2024 it flagged {COMMON.maFlagged} of {COMMON.maFound}.
          </p>
          <p>
            These are the detector&rsquo;s own counts. An AI agent also looked at 10 page crops from each file, to check that each one
            really shows that kind of math. That is not a measure of everything it might miss, and it is not a test with a screen reader.
          </p>
        </Note>

        <Note id="reader" title="Rules or a model?" short={`${RM.rulesRight} to ${RM.modelRight}`}>
          <p>
            Step three can be done two ways. By default it uses position rules: is one mark above another with a bar between them,
            is a mark raised and smaller, and so on. I also trained a small model to make the same calls from the marks&rsquo; position,
            size and the lines between them.
          </p>
          <p>
            On {RM.total} practice expressions from two files I kept for development (Massachusetts 2024 grade 10 and New York 2023 grade 3),
            the rules got {RM.rulesRight} right word for word and the model {RM.modelRight}. The model answers fewer ({RM.modelAnswered} against {RM.rulesAnswered}) but is right more often when it does
            answer ({percent(RM.modelRight, RM.modelAnswered)} against {percent(RM.rulesRight, RM.rulesAnswered)}). That is too close to call, so the rules stay the default.
          </p>
        </Note>

        <Note id="checker" title="What does the checker ask?" short="Three things">
          <ul>
            {CHECKS.map((c) => <li key={c.short}><b>{c.short}</b> {c.rest}</li>)}
          </ul>
        </Note>

        <ExpertNotes data={experts as ExpertData} />

        <Note id="results" title="The final test" short="Not run yet">
          <ResultsTable data={results as ResultsData} />
        </Note>

        <Note id="sources" title="Sources">
          <ul className="how-sources">
            <li>
              New York State&rsquo;s released 2023 Grade 3 math test, Question 16, the worksheet on the home page. The file has no alt
              text for its math. From the New York State Education Department. <i>2023 NYS Testing Program Grade 3 Mathematics Test
              Released Questions.</i> Internet. Available from{" "}
              <a href="https://www.nysedregents.org/ei/ei-math.html">nysedregents.org/ei/ei-math.html</a>; accessed 22 December 2026.
            </li>
            <li>
              Massachusetts&rsquo; released 2022 Grade 3 MCAS math test, whose math carries the state&rsquo;s own spoken labels, such as
              &ldquo;seven over four&rdquo; and &ldquo;48 divided by 6 equals n&rdquo;.
            </li>
            <li>
              Bell, E. &amp; Silverman, A. (2019). A survey of blind and low-vision youth, <i>Journal of Blindness Innovation and
              Research</i>, 9(1). About 85% of the 49 students said they got materials late, or couldn&rsquo;t use what was on the board, at
              least some of the time.
            </li>
            <li>Diane Brauner, Perkins School for the Blind, &ldquo;Accessibility of common math worksheet formats&rdquo;: JAWS reading 5/12 as &ldquo;512&rdquo;.</li>
            <li>
              U.S. Department of Justice web accessibility rule for state and local governments, 91 FR 20902 (Federal Register document
              2026-07663): public schools must meet WCAG 2.1 AA by April 2027 or April 2028, depending on size.
            </li>
          </ul>
        </Note>
      </Notes>

      <HowEnd />
    </main>
  );
}
