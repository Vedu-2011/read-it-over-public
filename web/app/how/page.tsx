import type { ReactNode } from "react";
import { percent, ResultsTable } from "@/components/ResultsTable";
import { Part } from "@/components/Part";
import { COPIED, CUT, PrintedLine, SPEECH, StoredRow, WORD_X_SCORE } from "@/components/how/LinePicture";
import numbers from "@/data/evidence-numbers.json";
import experts from "@/data/experts.json";
import story from "@/data/how-story.json";
import { EXTENSION_ZIP, REPO_URL, SITE_URL, VOICEOVER_NOTES } from "@/lib/links";
import { pageMeta } from "@/lib/share";
import "./how.css";

export const metadata = pageMeta(SITE_URL, "/how/", {
  title: "How it works",
  description: "How Read It Over finds the math in a worksheet PDF, checks it and writes it in as words, how it did on its final test, and what it can’t do.",
});

const { common: COMMON, rulesOrModel: RM, plainClaude: PC, practice: PRACTICE, firstLook: FIRST, secondLook: SECOND, tagged: TAGGED } = numbers;
const { finalA: A, finalB: B, finalC: C, finalNewYork: NY, finalKeys: KEYS } = numbers;
const L = story.letters;
const EXPERTS = experts.items.filter((i) => i.who.trim() && i.said.trim());
const grade = (doc: string) => doc.replace(/^ny2023g/, "");

const FINAL: { what: string; set: typeof A; key: string; more?: string }[] = [
  { what: "Massachusetts 2025 state tests", set: A, key: "The answers are the state’s own spoken text. The app learned from older tests in this series (2021 to 2023), so this is home ground." },
  { what: "New York and Oklahoma tests, Core Knowledge lessons", set: B, key: "AI wrote the answers from pictures of the pages.", more: `On the New York tests alone it read ${NY.right} of ${NY.of} right. It is the same series as the demo page.` },
  { what: "Real worksheets and lessons", set: C, key: `AI wrote the answers, and ${KEYS.corrected} of the ${C.of} were corrected before any run.` },
];
const sum = (k: "right" | "answered" | "wrong" | "wrongPowers" | "noKey") => A[k] + B[k] + C[k];

/** The longer story behind a few short lines. Never one inside another. */
function More({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="more">
      <summary>{title}</summary>
      <div className="more-say">{children}</div>
    </details>
  );
}

function Step({ id, title, picture, says, children }: { id?: string; title: string; picture: ReactNode; says: string; children: ReactNode }) {
  return (
    <li id={id} className="step">
      <div className="step-pic" role="img" aria-label={says}>{picture}</div>
      <div className="step-say">
        <h3>{title}</h3>
        {children}
      </div>
    </li>
  );
}

export default function HowPage() {
  return (
    <main id="main" className="how">
      <header className="how-top wrap">
        <h1 className="h1 page">How it works</h1>
        <p className="lead">
          A PDF can store a fraction as loose marks. Read It Over finds the marks, puts them back together, checks the result, and writes it
          into the same PDF as words.
        </p>
        <p id="private"><b>Your PDF is never uploaded.</b> It all runs in Python inside your browser tab.</p>
      </header>

      <section id="story" className="field-peach" aria-labelledby="story-h">
       <div className="wrap">
        <h2 id="story-h" className="h2">Four steps, on one real line</h2>
        <ol className="steps" role="list">
          <Step title="1. The file holds loose marks." picture={<StoredRow />} says={`The marks in the order the file stores them: ${story.story.expr.stored.split("").join(" ")}. The 9 and the 5 of the fraction come last.`}>
            <p>
              The 9 and the 5 of the fraction are stored last. Copied out by Chrome&rsquo;s PDF engine, the y and the x are not there at
              all: <span className="is-broken copied">{COPIED}</span>
            </p>
          </Step>
          <Step title="2. It finds the math." picture={<StoredRow scores />} says="Every mark on the line with its score. All of them are 0.98 or higher.">
            <p>
              A small finder I trained scores each mark from 0 to 1, using its character, place and size. {CUT} or more counts as math. The x in
              &ldquo;x-intercept&rdquo; got {WORD_X_SCORE}, so it stays a word. It does miss some: on this page, the bracket that closes (9, 0).
            </p>
          </Step>
          <Step id="reader" title="3. It puts the marks back." picture={<PrintedLine />} says="The line as the page prints it, with nine over a bar over five in blue.">
            <p>The 9 sits above a bar and the 5 sits below it, so they are one fraction. Simple rules about position decide this.</p>
          </Step>
          <Step
            id="checker"
            title="4. It checks, then writes the words."
            picture={
              <>
                <span className="check"><PrintedLine /><b className="is-fixed">{SPEECH}</b></span>
                <span className="check"><PrintedLine swapped /><b className="is-broken">Can&rsquo;t tell</b></span>
              </>
            }
            says={`The right line gets the words ${SPEECH}. The same line with the 9 and the 5 swapped gets Can’t tell.`}
          >
            <p>
              Three checks: every mark is used exactly once, the math lands where the page put it, and the words read back to the same math. Swap the 9 and the 5
              and it fails: neither number is where it should be next to the bar (gaps of &minus;12.2 and &minus;12.4 points). The words go into the PDF as a Formula tag ({story.story.fixed.formulasOnPage} on this page, {story.story.fixed.formulasInFile} in the whole test), and the page looks the same.
            </p>
          </Step>
        </ol>
        <p className="small">{story.story.source}.</p>
       </div>
      </section>

      <Part big id="limits" title="What it can’t do yet">
        <ul className="lines">
          <li><b>Scanned pages.</b> A picture of a page has no marks to read, and it says so.</li>
          <li><b>Graphs, pictures and charts.</b> It reads math, not images.</li>
          <li><b>Math drawn as shapes.</b> If the file stores no letters or numbers for it, the app can miss it and not know.</li>
          <li>
            <b>Some math on tagged pages</b> (pages that already carry labels for screen readers). It keeps those labels and adds math where it finds a safe place: {TAGGED.written} of {TAGGED.of} pieces on
            my practice worksheets. The rest goes in a copy you can open as a web page.
          </li>
          <li>
            <b>One screen reader tried, by a script.</b> In Preview on a Mac, VoiceOver gave the app&rsquo;s words for all 5 fractions on New York&rsquo;s Question 16 page, 4 of 4 pieces
            on a Census page, and all 21 on a NASA page. It calls each one an image. NVDA and JAWS are not tried. No blind person has tried it yet.{" "}
            <a href={VOICEOVER_NOTES} data-testid="voiceover-notes">How I checked (the NASA page was with the build before)</a>
          </li>
          <li>
            <b>Not every program passes the words on.</b> With the new way of writing them, a script got the words of all 41 pieces of math in three practice files and one New York page from Apple&rsquo;s PDFKit, and
            the math itself from Firefox&rsquo;s page, but the words of only 5 of 41 from Google&rsquo;s test build of Chrome.
          </li>
          <li><b>Only public practice PDFs.</b> States also make separate accessible editions of their live tests.</li>
        </ul>
        <p id="cant">
          <b>&ldquo;Can&rsquo;t tell.&rdquo;</b> A wrong answer read out loud is worse than no answer. So when a check fails, like on a smudge or a symbol it
          doesn&rsquo;t know yet (&pi; on a reference sheet), it shows you the spot and asks. Nothing it isn&rsquo;t sure of goes into the file unless a person confirms it.
        </p>
      </Part>

      <section id="first-look" className="field-deep on-deep" aria-labelledby="first-look-h">
       <div className="wrap">
        <h2 id="first-look-h" className="h2">How well it does</h2>
        <p className="lead">I locked the app, then ran it once on files it had never practiced on. That was December 24, 2026, and I won&rsquo;t run it again.</p>
        <ResultsTable rows={FINAL} />
        <div className="score-say">
        <p data-testid="final-answered">
          <b>When it gave an answer, {percent(sum("right"), sum("answered"))} were right</b> ({sum("right")} of {sum("answered")}). Counting everything it missed or couldn&rsquo;t tell, it
          is the {percent(A.right, A.of)}, {percent(B.right, B.of)} and {percent(C.right, C.of)} above. It also answered {sum("noKey")} pieces my answer keys don&rsquo;t cover, so nobody has graded those.
        </p>
        <p>
          <b>The middle row is a bad result.</b> {KEYS.nothingStored} of its {B.of} pieces have no letters or numbers stored in the PDF at that spot, so there is nothing for
          the app to read there. The rest do, and it still missed most of them.
        </p>
        </div>
        <More title="How I counted">
          <p>
            Other wording for the same math counts as right. Word for word, it is {percent(A.exact, A.of)}, {percent(B.exact, B.of)} and {percent(C.exact, C.of)}. A reading has to sit on the same spot as the
            answer. I picked that rule before the test; by my older rule {A.rightOldRule}, {B.rightOldRule} and {C.rightOldRule} are right.
          </p>
          <ul className="lines">
            {FINAL.map((r) => (
              <li key={r.what}>
                <b>{r.what}.</b> {r.key} It missed {r.set.missed}, said &ldquo;Can&rsquo;t tell&rdquo; on {r.set.cantTell}, and was sure but wrong on {r.set.wrong}. The 95% range for read right is {r.set.low}% to {r.set.high}%.
              </li>
            ))}
          </ul>
          <p>{sum("wrongPowers")} of the {sum("wrong")} wrong answers were on powers, like x².</p>
          <p>
            <b>Before the final test.</b> On {PRACTICE.files} practice files it reads {PRACTICE.right} of {PRACTICE.of} right ({percent(PRACTICE.right, PRACTICE.of)}). I fixed its mistakes on those, so that is too kind. On two sets of
            files it had never seen, it first read {FIRST.right} of {FIRST.of} right ({percent(FIRST.right, FIRST.of)}) and {SECOND.right} of {SECOND.of} ({percent(SECOND.right, SECOND.of)}). I have fixed mistakes from those since, so they are
            practice now too. AI wrote the answers for all three, and all three use my older rule.
          </p>
          <p>
            Step 3 can also use a small model I trained. On {RM.total} practice pieces from two files (Massachusetts 2024 grade 10 and New York 2023 grade 3) the
            rules got {RM.rulesRight} right word for word and the model {RM.modelRight}. The model answered fewer ({RM.modelAnswered} against {RM.rulesAnswered}) but was right more often
            when it did ({percent(RM.modelRight, RM.modelAnswered)} against {percent(RM.rulesRight, RM.rulesAnswered)}). Too close to call, so the rules stay.
          </p>
        </More>
       </div>
      </section>

      {EXPERTS.length > 0 && (
        <Part id="experts" title="What experts told me, and what I changed" testId="experts">
          <ul className="lines">
            {EXPERTS.map((e) => (
              <li key={e.said}>
                <p>{e.who} {e.said.charAt(0).toLowerCase() + e.said.slice(1)}</p>
                <p className="small">One person&rsquo;s advice, shared without their name. It is not an endorsement.</p>
              </li>
            ))}
            {/* his exact sentence, with his written permission (docs/FEEDBACK.md); nothing else from him goes here */}
            <li data-testid="mittelbach">
              <p>
                &ldquo;The goal we should target is to make truly accessible documents, not to work around bad implementations of some tools to obtain a fig leaf checkmark of
                approval.&rdquo; Frank Mittelbach, LaTeX Project, by email
              </p>
              <p className="small">He hasn&rsquo;t tested this app.</p>
            </li>
          </ul>
          <p id="say" data-testid="why-fourths">
            Massachusetts writes its fractions with &ldquo;over&rdquo;, so at first 4/4 came out as &ldquo;four over four&rdquo;. Now it says{" "}
            <b className="is-fixed">&ldquo;four fourths&rdquo;</b>. You can still pick &ldquo;over&rdquo; on the Fix page, and 2/1 or x/4 always use it.
          </p>
        </Part>
      )}

      <Part id="claude" title="Claude finds more math from a picture. This app puts the words into the file." testId="vs-claude">
        <p>
          On practice pages that came with an answer key (not the final test above), Claude (an AI model) read <b className="tnum">{PC.picture} of {PC.total}</b> right from a picture of the page. Mine
          read <b className="tnum">{PC.mine} of {PC.total}</b>.
        </p>
        <p>Mine is free, keeps the PDF on your computer, writes the words into it, and says &ldquo;Can&rsquo;t tell&rdquo; when a check fails.</p>
        <More title="How I compared them">
          <p>
            I gave Claude Opus 5.6 the same pages two ways, one request per page, and told it how to word the math. Asking cost ${PC.dollars}. I had used these pages
            to fix my app&rsquo;s mistakes, so the numbers favor mine. An answer counts when its words appear inside a longer one, for all three, so this is looser
            than counting word for word, where mine gets {RM.rulesRight} of {RM.total}.
          </p>
          <ul className="lines">
            <li><b>From a picture: {PC.picture} of {PC.total}.</b> Both misses are labels the publisher worded oddly (&ldquo;A equals I w&rdquo;), so it really got them all.</li>
            <li><b>From the stored text: {PC.text} of {PC.total}.</b> Three real misses are on New York Grade 3, Question 16. It read 2/1 as &ldquo;one half&rdquo; and did not say it was unsure.</li>
            <li><b>Read It Over: {PC.mine} of {PC.total}.</b> All 18 misses are on one formula sheet whose text is hidden.</li>
          </ul>
          <p>
            New York 2023, grades 4 to 8, has no answer key. Of my {PC.agreeTotal} confident readings, Claude agreed on {PC.agreePicture} of {PC.agreeTotal} from the picture
            (the rest are nine percents inside sentences, which Claude didn&rsquo;t list, and one answer line, &ldquo;x equals blank&rdquo;) and {PC.agreeText} of {PC.agreeTotal} from the stored text, mostly because the file stores some letters broken. Two readers can agree and still share a mistake.
          </p>
          <p>
            Claude also listed {PC.onlyPicture} of its {PC.pictureItems} items there that have no match in mine. Many are single letters or point names, which I leave out on purpose, and three are
            square roots we word differently. The real misses are mostly fractions and inequalities, on pages that are one big picture (19 of the 198 pages in the six tests) and inside
            drawn tables and diagrams.
          </p>
        </More>
      </Part>

      <div id="notes">
        <Part id="survey" title="How common is this?">
          <p>
            I measured 74 math test PDFs posted for 22 states and DC. <b>24 of 74</b> store words for even one piece of math. 47 store none. The other 3 were saved for my final test, so I didn&rsquo;t look.
          </p>
          <p id="counted">
            In New York&rsquo;s six released 2023 tests (grades 3 to 8), {COMMON.nyFlagged} of the {COMMON.nyFound} math expressions my detector found were stored out of order with no spoken
            label. In {COMMON.maFiles} Massachusetts test PDFs from 2021 to 2024, it was {COMMON.maFlagged} of {COMMON.maFound}.
          </p>
          <More title="How I counted these">
            <p>
              The 74 were checked on December 23, 2026: one PDF each for grades 3, 5, 8 and high school, where I could reach one. 28 of 51 places have no PDF in it, so it is not a random
              sample. 4 of the 24 are close calls. States offer other versions too, like braille and large print. This says nothing about any state following any law.
            </p>
            <p>
              The New York and Massachusetts counts are my detector&rsquo;s own. An AI agent also looked at 10 page crops from each file to check that each really shows that kind of math. That does
              not measure what it might miss. None of this is a test with a screen reader.
            </p>
          </More>
        </Part>

        <Part id="letters" title="New York’s missing letters" testId="missing-letters">
          <p>
            In New York&rsquo;s released 2023 tests, {L.total} math letters on {L.pages} pages ({L.total - L.pi} algebra letters like x and y, plus {L.pi} &pi; signs) come out of the file as
            nothing at all.
          </p>
          <dl className="pair">
            <div className="is-before">
              <dt>Copied out by Chrome&rsquo;s PDF engine</dt>
              <dd className="is-broken">{L.line.before}</dd>
            </div>
            <div className="is-after">
              <dt>Read by Read It Over</dt>
              <dd className="is-fixed">{L.line.afterParts.map((p, k) => (p.sup ? <sup key={k}>{p.t}</sup> : <span key={k}>{p.t}</span>))}</dd>
            </div>
          </dl>
          <More title="Why, and where">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={L.line.image.src} width={L.line.image.w} height={L.line.image.h} loading="lazy" decoding="async" alt={`The printed line: ${L.line.after}, with the 3 written as a power of c.`} />
            <p className="small">{L.line.source}.</p>
            <p>
              The file stores the two halves of each of these characters the wrong way round. The halves say which one goes first, so Read It Over puts each letter back. By grade:{" "}
              {L.files.map((f) => (f.letters ? `grade ${grade(f.doc)}, ${f.letters} on ${f.pages} ${f.pages === 1 ? "page" : "pages"}` : `grade ${grade(f.doc)}, none`)).join("; ")}.
            </p>
            <p>&ldquo;Copied out&rdquo; is {L.line.beforeTool}. I counted the letters that read differently when my fix is turned off.</p>
          </More>
        </Part>

        <Part id="extension" title="Use it in Chrome">
          <p>The same tool as a Chrome extension. Right-click a link to a PDF and pick &ldquo;Fix and hear this PDF&rdquo;, or press its button and choose a file.</p>
          <ol className="lines numbered">
            <li><a href={EXTENSION_ZIP} download data-testid="extension-zip">Download the extension</a> (a 10 MB zip file) and unzip it. Keep the &ldquo;read-it-over&rdquo; folder where it is.</li>
            <li>Type <b>chrome://extensions</b> in the address bar and turn on <b>Developer mode</b>, at the top right.</li>
            <li>Press <b>Load unpacked</b> and pick the folder.</li>
          </ol>
          <p className="small">For Chrome on a computer. I haven&rsquo;t tried Edge or Brave. It is not in the Chrome Web Store. Your PDF is never uploaded.</p>
          {REPO_URL && <p><a href={REPO_URL} data-testid="repo-link">See all the code</a></p>}
        </Part>
      </div>

      <Part id="sources" title="Sources">
        <ul className="lines sources">
          <li>
            The worksheet on the home page is Question 16 of New York&rsquo;s 2023 Grade 3 math test. The file has no alt text for its math. From the New York State Education Department.{" "}
            <i>2023 NYS Testing Program Grade 3 Mathematics Test Released Questions.</i> Internet. Available from{" "}
            <a href="https://www.nysedregents.org/ei/ei-math.html">nysedregents.org/ei/ei-math.html</a>; accessed 22 December 2026.
          </li>
          <li>
            Massachusetts&rsquo; <a href="https://www.doe.mass.edu/mcas/2022/release/gr3-math.pdf">released 2022 Grade 3 MCAS math test</a>, whose math carries the state&rsquo;s own spoken
            labels, such as &ldquo;seven over four&rdquo; and &ldquo;48 divided by 6 equals n&rdquo;.
          </li>
          <li>
            Bell, E. &amp; Silverman, A. (2019).{" "}
            <a href="https://nfb.org/images/nfb/publications/jbir/jbir19/jbir090101.html">Access to Math and Science Content for Youth Who Are Blind or Visually Impaired</a>,{" "}
            <i>Journal of Blindness Innovation and Research</i>, 9(1). About 85% of the 49 students said they got materials late, or couldn&rsquo;t use what was on the board, at least some of the
            time.
          </li>
          <li>
            Diane Brauner, Perkins School for the Blind,{" "}
            <a href="https://www.perkins.org/resource/accessibility-of-common-math-worksheet-formats/">Accessibility of common math worksheet formats</a>: the screen reader JAWS read five
            twelfths as &ldquo;512&rdquo; in a PDF.
          </li>
          <li>
            U.S. Department of Justice,{" "}
            <a href="https://www.federalregister.gov/documents/2026/04/20/2026-07663/extension-of-compliance-dates-for-nondiscrimination-on-the-basis-of-disability-accessibility-of-web">web accessibility rule for state and local governments</a>,
            91 FR 20902 (Federal Register document 2026-07663): public schools must meet WCAG 2.1 AA by April 2027 or April 2028, depending on size.
          </li>
        </ul>
      </Part>
    </main>
  );
}
