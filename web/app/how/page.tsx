import type { Metadata } from "next";
import results from "@/data/results.json";
import experts from "@/data/experts.json";
import { MathFrac } from "@/components/MathFrac";
import { ResultsTable, type ResultsData } from "@/components/ResultsTable";
import { ExpertNotes, type ExpertData } from "@/components/ExpertNotes";
import { HowStory, STORY_SOURCE } from "@/components/how/HowStory";
import { PlainClaude } from "@/components/how/PlainClaude";
import { MissingLetters } from "@/components/how/MissingLetters";
import { More } from "@/components/how/More";
import { Band, Flat } from "@/components/how/Band";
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

const LIMITS = [
  { short: "Scanned pages.", rest: "If a page is a picture, there are no marks to read, and it says so." },
  { short: "Pages that already have tags.", rest: "They are left alone, so it won’t undo work someone already did." },
  { short: "Graphs, pictures and charts.", rest: "It reads math expressions, not images." },
  {
    short: "No screen reader tried yet.",
    rest: "The sound on the home page is my computer’s synthetic voice reading the file’s text. I have not tried a screen reader on these files yet.",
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
        <div className="how-intro">
          <h2 id="story-h" className="how-h2">One line from a real test</h2>
          <p className="story-source">{STORY_SOURCE}. Everything below is the engine&rsquo;s own output on that page.</p>
        </div>
        <HowStory />
      </section>

      <Band id="private" title="Your PDF is never uploaded." look="paper" giant>
        <p className="how-big">The whole thing runs in Python inside your browser tab.</p>
      </Band>

      <Band id="claude" title="Next to plain Claude, on practice pages" testId="vs-claude" look="paper">
        <PlainClaude />
      </Band>

      <Band id="letters" title="New York’s missing letters" testId="missing-letters" look="night">
        <MissingLetters />
      </Band>

      <Band id="reader" title="Rules or a model" look="paper">
        <p className="how-pair tnum" aria-hidden="true"><b>59</b> <span>to</span> <b>58</b></p>
        <p className="how-big">My rules got 59 of 108 exactly right, my trained model 58. Too close to call, so the rules stay.</p>
        <More about="rules or a model">
          <p>
            Step three can be done two ways. By default it uses position rules I wrote: is one mark above another with a bar between them,
            is a mark raised and smaller, and so on. I also trained a small model to make the same calls from the marks&rsquo; position,
            size and the lines between them.
          </p>
          <p>
            On 108 practice expressions from two files I kept for development (Massachusetts 2024 grade 10 and New York 2023 grade 3),
            the rules got 59 exactly right and the model 58. The model answers fewer (79 against 90) but is right more often when it does
            answer (73% against 66%). That is too close to call, so the rules stay the default.
          </p>
        </More>
      </Band>

      <Band id="say" title="Why it says “four fourths”" testId="why-fourths" look="peach">
        <p className="say-swap" aria-hidden="true"><s>four over four</s> <b>four fourths</b></p>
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
      </Band>

      <Band id="checker" title="The checker asks three things" look="paper">
        <ul className="how-lines">
          {CHECKS.map((c) => <li key={c.short}>{c.short}</li>)}
        </ul>
        <More about="the checker">
          <ul>
            {CHECKS.map((c) => <li key={c.short}><b>{c.short}</b> {c.rest}</li>)}
          </ul>
        </More>
      </Band>

      <Band id="cant" title="“Can’t tell”" look="cobalt" giant>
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
      </Band>

      <Band id="counted" title="How common this is" look="paper">
        <p className="how-huge tnum" aria-hidden="true">133 <span>of 133</span></p>
        <p className="how-big">Every math expression my detector found in New York&rsquo;s six 2023 tests was stored out of order with no spoken label.</p>
        <More about="how common this is">
          <p>
            My detector found 133 math expressions in New York&rsquo;s six released 2023 tests (grades 3 to 8), and all 133 were stored out
            of order with no spoken label. In 22 Massachusetts test PDFs from 2021 to 2024 it flagged 7 of 681.
          </p>
          <p>
            These are the detector&rsquo;s own counts. I checked 10 page crops by eye in each file to make sure each one really shows that
            kind of math. That is not a measure of everything it might miss, and it is not a test with a screen reader.
          </p>
        </More>
      </Band>

      <Band id="results" title="Test results" look="paper">
        <ResultsTable data={results as ResultsData} />
      </Band>

      <Flat className="how-experts">
        <ExpertNotes data={experts as ExpertData} />
      </Flat>

      <Band id="limits" title="What it can’t do yet" look="night">
        <ul className="how-lines">
          {LIMITS.map((l) => <li key={l.short}>{l.short} <span>{l.rest}</span></li>)}
        </ul>
      </Band>

      <Band id="sources" title="Sources" look="paper">
        <ul className="how-sources">
          <li>
            New York State&rsquo;s released 2023 Grade 3 math test, Question 16, the worksheet on the home page. The file has no alt
            text for its math.
          </li>
          <li>
            Massachusetts&rsquo; released 2022 Grade 3 MCAS math test, whose math has descriptions written by people, such as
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
      </Band>
    </main>
  );
}
