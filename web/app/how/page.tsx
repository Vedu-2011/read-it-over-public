import type { Metadata } from "next";
import results from "@/data/results.json";
import experts from "@/data/experts.json";
import { MathFrac } from "@/components/MathFrac";
import { ResultsTable, type ResultsData } from "@/components/ResultsTable";
import { ExpertNotes, type ExpertData } from "@/components/ExpertNotes";

export const metadata: Metadata = { title: "How it works" };

const STEPS = [
  {
    name: "Find the marks",
    body: "I pull every character and every drawn line out of the PDF, with its exact spot and size. A fraction is a 4, a short bar, and another 4 stacked on top of each other.",
  },
  {
    name: "Decide how they fit",
    body: "For each pair of marks the reader decides how they relate: one over the other, a small raised power, side by side, or inside a root. That gives a tree: a fraction with 4 on top and 4 below.",
  },
  {
    name: "Check the answer",
    body: "Before anything is said, a checker tests the tree three ways. If any test fails, the answer is “Can’t tell”.",
  },
  {
    name: "Write it back",
    body: "The words go into the same PDF as a tagged formula, in reading order. The page looks exactly the same. A web copy with real math markup comes along too.",
  },
];

const CHECKS = [
  "Every mark is used exactly once. Nothing left over, nothing counted twice, and every fraction bar belongs to a fraction.",
  "The math lands where the page put it. The checker works out where each piece should sit (top number above the bar, a power raised and smaller) and compares that with where the marks really are.",
  "The words read back to the same math. “four fourths” is turned back into a tree, and it has to match the tree it came from.",
];

export default function HowPage() {
  return (
    <main id="main" className="mx-auto max-w-5xl px-5 pt-10 sm:px-8 sm:pt-14">
      <h1 className="font-display text-[clamp(2.4rem,5.6vw,4.6rem)] font-extrabold">How it works</h1>
      <p className="mt-3 max-w-[60ch] text-[1.15rem] text-[var(--ink-2)]">
        A screen reader can only say what the PDF stores. When a worksheet stores <span className="tnum">4? 4</span> instead of a fraction,
        that’s what a student hears. Read It Over rebuilds the fraction from where the marks sit on the page.
      </p>

      <section aria-labelledby="steps-h" className="mt-14">
        <h2 id="steps-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">Four steps, all inside your browser</h2>
        <ol className="flow mt-8" aria-describedby="flow-note">
          {STEPS.map((step, i) => (
            <li key={step.name} className="flow-step">
              <span className="flow-num tnum" aria-hidden="true">{i + 1}</span>
              <h3 className="font-display text-[1.3rem] font-bold">{step.name}</h3>
              <p className="mt-2 text-[var(--ink-2)]">{step.body}</p>
            </li>
          ))}
        </ol>
        <p id="flow-note" className="mt-5 max-w-[60ch] text-[var(--ink-2)]">
          The whole thing runs in Python inside this tab. Your PDF is never uploaded.
        </p>
      </section>

      <section aria-labelledby="reader-h" className="mt-16 max-w-[62ch]">
        <h2 id="reader-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">The reader</h2>
        <p className="mt-4">
          Step two is where the thinking happens. Right now it uses position rules I wrote: is one mark above the other with a bar between
          them, is a mark raised and smaller, and so on.
        </p>
        <p className="mt-4">
          I’m training a small model to make the same decisions from the marks’ position, size and the lines between them. It learns from
          Massachusetts’ released math tests, which come with descriptions people wrote, like “seven over four”. The model only replaces the
          rules if it does better on test files it has never seen. If it doesn’t, I’ll say so here.
        </p>
      </section>

      <section aria-labelledby="say-h" className="mt-16 max-w-[62ch]" data-testid="why-fourths">
        <h2 id="say-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">Why it says “four fourths”</h2>
        <p className="mt-4">
          Massachusetts writes its test fractions with “over”, so I first had it say “four over four”. An expert told me to say fractions
          the way a teacher does, so I changed it to “four fourths”.
        </p>
        <p className="mt-4 text-[var(--ink-2)]">
          Teachers who want the Massachusetts wording can pick “four over four” on the Fix page. Fractions like 2/1 or x/4 still use “over”.
        </p>
      </section>

      <section aria-labelledby="checker-h" className="mt-16 max-w-[62ch]">
        <h2 id="checker-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">The checker</h2>
        <ul className="mt-4 space-y-4">
          {CHECKS.map((c) => (
            <li key={c} className="check-item">{c}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="cant-h" className="mt-16 max-w-[62ch]">
        <h2 id="cant-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">“Can’t tell”</h2>
        <p className="mt-4">
          A wrong answer read out loud is worse than no answer. So when a check fails, Read It Over doesn’t guess. It shows the teacher a
          picture of that spot and asks: type what it says, or leave it out. Nothing it isn’t sure of goes into the file unless a person
          confirms it.
        </p>
        <p className="mt-4">
          For example, <MathFrac n="4" d="4" /> passes every check and is written as “four fourths”. A smudge, a symbol it doesn’t know, or
          a mark left over would send it to “Can’t tell” instead.
        </p>
      </section>

      <section aria-labelledby="results-h" className="mt-16">
        <h2 id="results-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">Test results</h2>
        <ResultsTable data={results as ResultsData} />
      </section>

      <ExpertNotes data={experts as ExpertData} />

      <section aria-labelledby="sources-h" className="mt-16 max-w-[66ch]">
        <h2 id="sources-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">Sources</h2>
        <ul className="mt-4 space-y-4">
          <li>
            New York State’s released 2023 Grade 3 math test, Question 16. The text stored in the file reads “Which fraction is equivalent to |
            A B C D | 2 1 2 2 4 1 4 2 | 4? 4”, and the file has no alt text for its math.
          </li>
          <li>
            Massachusetts’ released 2022 Grade 3 MCAS math test, whose math has descriptions written by people, such as “seven over four” and
            “48 divided by 6 equals n”.
          </li>
          <li>
            Bell, E. &amp; Silverman, A. (2019). A survey of blind and low-vision youth, <i>Journal of Blindness Innovation and Research</i>, 9(1).
            About 85% of the 49 students said they got materials late, or couldn’t use what was on the board, at least some of the time.
          </li>
          <li>Diane Brauner, Perkins School for the Blind, “Accessibility of common math worksheet formats”: JAWS reading 5/12 as “512”.</li>
          <li>
            U.S. Department of Justice web accessibility rule for state and local governments, 91 FR 20902 (Federal Register document
            2026-07663): public schools must meet WCAG 2.1 AA by April 2027 or April 2028, depending on size.
          </li>
        </ul>
      </section>

      <section id="limits" aria-labelledby="limits-h" className="mt-16 max-w-[66ch] scroll-mt-24">
        <h2 id="limits-h" className="font-display text-[clamp(1.7rem,3.4vw,2.5rem)] font-extrabold">What it can’t do yet</h2>
        <ul className="mt-4 space-y-4">
          <li>Scanned pages. If a page is a picture, there are no marks to read, and it says so.</li>
          <li>Pages that already have tags are left alone, so it won’t undo work someone already did.</li>
          <li>Graphs, pictures and charts. It reads math expressions, not images.</li>
          <li>The sound on the home page is a synthetic voice reading the file’s text. It is not a recording of a screen reader.</li>
          <li>
            States also make separate accessible editions of their live tests. This is about the public practice PDFs teachers download and
            hand out.
          </li>
        </ul>
      </section>
    </main>
  );
}
