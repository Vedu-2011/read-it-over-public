import type { Metadata } from "next";
import results from "@/data/results.json";
import experts from "@/data/experts.json";
import { MathFrac } from "@/components/MathFrac";
import { ResultsTable, type ResultsData } from "@/components/ResultsTable";
import { ExpertNotes, type ExpertData } from "@/components/ExpertNotes";
import { FILE_SAYS } from "@/lib/hear";
import "./how.css";

export const metadata: Metadata = { title: "How it works" };

const STEPS = [
  {
    name: "Every mark lights up.",
    body: "Inside your browser, I read every letter, digit and line the PDF draws, with its exact spot and size on the page.",
  },
  {
    name: "The math is found.",
    body: "Position rules and a small trained finder pick out which marks are math. On Question 16 that is five fractions.",
  },
  {
    name: "Each one is rebuilt, or it says “Can’t tell”.",
    body: "The marks are put back together as a tree: a fraction with 4 on top and 4 below. A checker holds the tree up against the page. If anything doesn’t fit, it asks you instead of guessing.",
  },
  {
    name: "The words go into the same PDF.",
    body: "Each expression gets a Formula tag holding its words, in reading order. The page looks exactly the same. A web copy with real math markup comes along too.",
  },
];

const CHECKS = [
  "Every mark is used exactly once. Nothing left over, nothing counted twice, and every fraction bar belongs to a fraction.",
  "The math lands where the page put it. The checker works out where each piece should sit (top number above the bar, a power raised and smaller) and compares that with where the marks really are.",
  "The words read back to the same math. “four fourths” is turned back into a tree, and it has to match the tree it came from.",
];

function Part({ id, label, title, children, testId }: { id: string; label: string; title: string; children: React.ReactNode; testId?: string }) {
  return (
    <section id={id} className="how-part" aria-labelledby={`${id}-h`} data-testid={testId}>
      <p className="how-label" aria-hidden="true">{label}</p>
      <div className="how-body">
        <h2 id={`${id}-h`} className="how-h2">{title}</h2>
        {children}
      </div>
    </section>
  );
}

export default function HowPage() {
  return (
    <main id="main" className="how">
      <header className="how-top">
        <h1 className="how-h1">How it works</h1>
        <p className="how-lead">
          A PDF keeps its math as loose characters in the order they were drawn. On New York&rsquo;s released Grade 3 test, the text
          stored for Question 16 is <q className="how-stored">{FILE_SAYS}</q> Read It Over rebuilds each expression from where its
          marks sit on the page, and writes the words back into the same file.
        </p>
      </header>

      <Part id="steps" label="01" title="Four steps, all inside your browser">
        <ol className="how-steps">
          {STEPS.map((step, i) => (
            <li key={step.name} className="how-step">
              <span className="how-n" aria-hidden="true">{i + 1}</span>
              <div>
                <h3 className="how-h3">{step.name}</h3>
                <p>{step.body}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="how-quiet">The whole thing runs in Python inside this tab. Your PDF is never uploaded.</p>
      </Part>

      <Part id="reader" label="02" title="Rules or a model">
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
      </Part>

      <Part id="say" label="03" title="Why it says “four fourths”" testId="why-fourths">
        <p>
          Massachusetts writes its test fractions with &ldquo;over&rdquo;, so I first had it say &ldquo;four over four&rdquo;. An expert
          told me to say fractions the way a teacher does, so I changed it to &ldquo;four fourths&rdquo;.
        </p>
        <p className="how-quiet">
          Teachers who want the Massachusetts wording can pick &ldquo;four over four&rdquo; on the Fix page. Fractions like 2/1 or x/4
          still use &ldquo;over&rdquo;.
        </p>
      </Part>

      <Part id="checker" label="04" title="The checker">
        <ul className="how-list">
          {CHECKS.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      </Part>

      <Part id="cant" label="05" title="“Can’t tell”">
        <p>
          A wrong answer read out loud is worse than no answer. So when a check fails, Read It Over doesn&rsquo;t guess. It shows the
          teacher a picture of that spot and asks: type what it says, or leave it out. Nothing it isn&rsquo;t sure of goes into the file
          unless a person confirms it.
        </p>
        <p>
          For example, <MathFrac n="4" d="4" /> passes every check and is written as &ldquo;four fourths&rdquo;. A smudge, a symbol it
          doesn&rsquo;t know yet (like &pi; on a reference sheet), or a mark left over sends it to &ldquo;Can&rsquo;t tell&rdquo; instead.
        </p>
      </Part>

      <Part id="counted" label="06" title="How common this is">
        <p className="how-count" aria-hidden="true">
          133 <span>of 133</span>
        </p>
        <p>
          My detector found 133 math expressions in New York&rsquo;s six released 2023 tests (grades 3 to 8), and all 133 were stored out
          of order with no spoken label. In 22 Massachusetts test PDFs from 2021 to 2024 it flagged 7 of 681.
        </p>
        <p className="how-quiet">
          These are the detector&rsquo;s own counts. I checked 10 page crops by eye in each file to make sure each one really shows that
          kind of math. That is not a measure of everything it might miss, and it is not a test with a screen reader.
        </p>
      </Part>

      <Part id="results" label="07" title="Test results">
        <ResultsTable data={results as ResultsData} />
      </Part>

      <div className="how-experts">
        <ExpertNotes data={experts as ExpertData} />
      </div>

      <Part id="sources" label="08" title="Sources">
        <ul className="how-list">
          <li>
            New York State&rsquo;s released 2023 Grade 3 math test, Question 16. The file has no alt text for its math, and its stored
            text is in the order shown at the top of this page.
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
      </Part>

      <Part id="limits" label="09" title="What it can’t do yet">
        <ul className="how-list">
          <li>Scanned pages. If a page is a picture, there are no marks to read, and it says so.</li>
          <li>Pages that already have tags are left alone, so it won&rsquo;t undo work someone already did.</li>
          <li>Graphs, pictures and charts. It reads math expressions, not images.</li>
          <li>
            The sound on the home page is my computer&rsquo;s synthetic voice reading the file&rsquo;s text. I have not tried a screen
            reader on these files yet.
          </li>
          <li>
            States also make separate accessible editions of their live tests. This is about the public practice PDFs teachers download
            and hand out.
          </li>
        </ul>
      </Part>
    </main>
  );
}
