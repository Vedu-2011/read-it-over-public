"use client";
import { Fragment } from "react";
import type { FractionStyle } from "@/lib/types";
import { pageList } from "./reading";
import type { Standing } from "./report";
import type { Example, Part } from "./script";

export interface FinishProps {
  now: Standing;
  /** pages in the file */
  count: number;
  /** some pages have not been read yet */
  reading: boolean;
  /** every page has its words, but they are being read again in the other fraction style: a copy saved now would mix both */
  rereading: boolean;
  /** the reader is done with every page, so the PDF is being written */
  writing: boolean;
  fixReady: boolean;
  fixError: string | null;
  /** one line of this file, before and after */
  example: Example | null;
  style: FractionStyle;
  onStyle: (s: FractionStyle) => void;
  onPdf: () => void;
  onWeb: () => void;
  onAgain: () => void;
}

const KIND_WORD: Record<string, string> = { table: "a table", diagram: "a drawing", picture: "a picture" };

/** The pages a person still has to look at: pictures, pages I could not read, and drawings nobody has described. */
export function pagesToCheck(s: Pick<Standing, "picture" | "failed" | "drawings">): number[] {
  return [...new Set([...s.picture, ...s.failed, ...s.drawings.map((d) => d.page)])].sort((a, b) => a - b);
}

/** One plain line that says what is done and what still needs a person. `check` = pages a person still has to look at. */
export function statement(found: number, left: number, pages = 1, check = 0, where = "now"): string {
  const people = check === 1 ? "One page still needs a person." : `${check} pages still need a person.`;
  if (found === 0) {
    if (check > 0) return `I found no math I could read. ${people}`;
    return pages > 1 ? "I found no math to read in this file." : "I found no math to read on this page.";
  }
  if (left > 0) {
    const math = left === 1 ? "One piece of math" : `${left} pieces of math`;
    if (check > 0) return `${math} and ${check === 1 ? "one page" : `${check} pages`} still need you.`;
    return left === 1 ? "One piece of math still needs you." : `${left} pieces of math still need you.`;
  }
  const done = where === "now" ? "reads out loud now" : `reads out loud ${where}`;
  const all = found === 2 ? "Both pieces of math" : `All ${found} pieces of math`;
  if (check > 0) return found === 1 ? `The one piece of math ${done}. ${people}` : `${all} ${done.replace("reads", "read")}. ${people}`;
  return found === 1 ? `The one piece of math I found ${done}.` : `Every piece of math I found ${done}.`; // found, not "on this page"
}

/** "a drawing, a drawing and a table" said once each: "2 drawings and a table" */
export function drawingWords(kinds: string[]): string {
  const counts = new Map<string, number>();
  for (const k of kinds) {
    const w = KIND_WORD[k] ?? "a drawing";
    counts.set(w, (counts.get(w) ?? 0) + 1);
  }
  const parts = [...counts].map(([w, n]) => (n === 1 ? w : `${n} ${w.slice(2)}s`));
  return parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

const them = (n: number) => (n === 1 ? "it" : "them");

/** Where the drawings nobody has described are, in one line however many pages have them. */
export function drawingNote(ds: Standing["drawings"]): string {
  const kinds = ds.flatMap((d) => d.kinds);
  return `${pageList(ds.map((d) => d.page))} ${ds.length === 1 ? "has" : "have"} ${drawingWords(kinds)} I did not read. A person needs to describe ${them(kinds.length)}.`;
}

/** The big line in two sizes: what is done, then (smaller, on its own line) what still needs a person. */
export function splitSay(say: string): [string, string] {
  const at = say.indexOf(". ");
  return at < 0 ? [say, ""] : [say.slice(0, at + 1), say.slice(at + 2)];
}

/** Why a PDF with its own reading tags gets the web copy only. */
function taggedWords(s: Standing): string {
  const web = s.left === 0 ? "The web copy has all of it." : `The web copy has the ${s.read} that ${s.read === 1 ? "reads" : "read"} out loud, and marks the ${s.left} I can't tell.`;
  return `This PDF came with its own reading tags, and I don't write over those yet. So I can't put the math into this PDF. ${web}`;
}

/** A piece of math this short ("2 2", "four fourths") never breaks across two lines; a longer one may, so it fits a phone. */
const MARK_WHOLE_CHARS = 18;
/** a "?" or "." right after the math stays on the math's line instead of standing alone on the next */
const GLUED = /^[?.!,:;]/;

function Sentence({ label, parts, now }: { label: string; parts: Part[]; now?: boolean }) {
  return (
    <div className="pl-says" data-now={now || undefined} data-testid={now ? "says-now" : "said-before"}>
      <h3>{label}</h3>
      <p>
        {parts.map((p, i) => (
          <Fragment key={i}>
            {i > 0 && (GLUED.test(p.text) ? "\u00a0" : " ")}
            {p.math ? <mark data-short={p.text.length <= MARK_WHOLE_CHARS || undefined}>{p.text}</mark> : p.text}
          </Fragment>
        ))}
      </p>
    </div>
  );
}

/** The plain count, one line before and after, the two downloads, and every page I could not fix, said plainly. */
export function Finish(p: FinishProps) {
  const s = p.now;
  // Nothing could go into the PDF (most often: it came with its own reading tags). Then the words live in the web copy only.
  const webOnly = s.read > 0 && s.inPdf === 0;
  const none = !p.reading && s.found === 0;
  const noPdf = webOnly || (!p.reading && !!p.fixError); // the web copy is all there is to save
  const someWebOnly = !noPdf && s.inPdf > 0 && s.inPdf < s.read;
  const check = p.reading ? [] : pagesToCheck(s);
  const say = p.reading ? "I'm still reading this file." : statement(s.found, s.left, p.count, check.length, noPdf && s.found > 0 && s.left === 0 ? "in the web copy" : "now");
  const [lead, rest] = splitSay(say);
  // "0 left for you" over a list of pages to check reads as "all done": the pages get their own number instead
  const showLeft = s.left > 0 || check.length === 0;
  const x = p.reading ? null : p.example;
  const inWebOnly = !!x && (noPdf || s.tagged.includes(x.page) || s.notFixed.some((n) => n.page === x.page));
  const notes = s.picture.length + s.failed.length + s.notFixed.length + s.drawings.length + (s.allTagged ? 0 : s.tagged.length) > 0 || someWebOnly;
  return (
    <section className="pl-finish" aria-labelledby="pl-finish-title" data-testid="finish">
      <div className="pl-band">
        <div className="pl-band-top">
          <h2 id="pl-finish-title" className="pl-band-say" tabIndex={-1}>
            {lead}
            {rest && (
              <>
                {" "}
                <span className="pl-band-rest">{rest}</span>
              </>
            )}
          </h2>
          <p className="pl-count" data-testid="count" data-n={2 + Number(showLeft) + Number(check.length > 0)}>
            <span className="pl-stat">
              <span className="pl-count-n tnum">{s.found}</span> pieces found<span className="pl-sep">,</span>
            </span>{" "}
            <span className="pl-stat">
              <span className="pl-count-n tnum">{s.read}</span> read out loud<span className="pl-sep">,</span>
            </span>{" "}
            {showLeft && (
              <span className="pl-stat" data-left={s.left > 0 || undefined}>
                <span className="pl-count-n tnum">{s.left}</span> left for you<span className="pl-sep">{check.length ? "," : "."}</span>
              </span>
            )}
            {showLeft && check.length > 0 && " "}
            {check.length > 0 && (
              <span className="pl-stat" data-left data-testid="count-check">
                <span className="pl-count-n tnum">{check.length}</span> {check.length === 1 ? "page" : "pages"} to check by hand<span className="pl-sep">.</span>
              </span>
            )}
          </p>
        </div>
        {s.allTagged && !p.reading && (
          <p className="pl-band-note" data-testid="note-tagged">
            {taggedWords(s)}
          </p>
        )}
        {x && (
          <div className="pl-pair" role="group" aria-label={`One line from page ${x.page}, before and after`} data-testid="pair">
            <Sentence label="The file said" parts={x.said} />
            <Sentence label={inWebOnly ? "The web copy says" : "It says now"} parts={x.says} now />
          </div>
        )}
        <div className="pl-downloads">
          {none ? (
            <button type="button" className="pl-btn pl-btn-big" onClick={p.onAgain} data-testid="again">
              Try another worksheet
            </button>
          ) : noPdf && !p.reading ? (
            <button type="button" className="pl-btn pl-btn-big" onClick={p.onWeb} disabled={p.rereading} data-testid="download-web">
              Download the web copy
            </button>
          ) : (
            <>
              <button type="button" className="pl-btn pl-btn-big" onClick={p.onPdf} disabled={!p.fixReady} data-testid="download-pdf">
                Download the fixed PDF
              </button>
              <button type="button" className="pl-btn-quiet pl-btn-big" onClick={p.onWeb} disabled={p.reading || p.rereading} data-testid="download-web">
                Web copy
              </button>
              {!p.fixReady && (
                <p className="pl-wait" data-testid="fix-wait">
                  {p.writing ? "Writing the fixed PDF…" : "The fixed PDF is ready soon after I finish reading."}
                </p>
              )}
            </>
          )}
        </div>
      </div>
      {p.fixError && !none && (
        <p className="pl-warn" role="alert">
          {p.fixError}
        </p>
      )}

      {!none && <fieldset className="pl-style">
        <legend>Say fractions like</legend>
        {(
          [
            ["teacher", "four fourths"],
            ["over", "four over four"],
          ] as const
        ).map(([v, label]) => (
          <label key={v} className="pl-style-opt" data-on={p.style === v || undefined}>
            <input type="radio" name="pl-style" value={v} checked={p.style === v} onChange={() => p.onStyle(v)} data-testid={`style-${v}`} aria-describedby="pl-style-note" />
            {label}
          </label>
        ))}
        <p id="pl-style-note">Pick the way you say it in class. Every fraction in the file follows it, and words you typed stay.</p>
      </fieldset>}

      {notes && !p.reading && (
        <ul className="pl-notes" data-testid="report-notes">
          {someWebOnly && (
            <li data-testid="note-partly">
              {s.inPdf} of the {s.read} pieces are in the fixed PDF. The web copy has all {s.read}.
            </li>
          )}
          {!s.allTagged && s.tagged.length > 0 && (
            <li data-testid="note-tagged">
              {pageList(s.tagged)} came with {s.tagged.length === 1 ? "its" : "their"} own reading tags, and I don&apos;t write over those yet. The math there is in the web copy only.
            </li>
          )}
          {s.picture.length > 0 && (
            <li data-testid="note-picture">
              {pageList(s.picture)} {s.picture.length === 1 ? "is a picture" : "are pictures"}. I could not read {them(s.picture.length)}. A person needs to check{" "}
              {s.picture.length === 1 ? "that page" : "those pages"}.
            </li>
          )}
          {s.failed.length > 0 && (
            <li data-testid="note-failed">
              I could not read {pageList(s.failed).replace("Page", "page")}. Nothing on {s.failed.length === 1 ? "it" : "them"} was changed. A person needs to check{" "}
              {s.failed.length === 1 ? "that page" : "those pages"}.
            </li>
          )}
          {s.notFixed.map((n) => (
            <li key={`nf-${n.page}`} data-testid="note-not-fixed">
              Page {n.page}: I could not put {n.pieces} {n.pieces === 1 ? "piece" : "pieces"} of math into the PDF. The web copy still has {them(n.pieces)}.
            </li>
          ))}
          {s.drawings.length > 0 && <li data-testid="note-drawing">{drawingNote(s.drawings)}</li>}
        </ul>
      )}

      <div className="pl-after">
        {!none && (
          <button type="button" className="pl-btn-quiet" onClick={p.onAgain} data-testid="again">
            Try another worksheet
          </button>
        )}
        <p className="pl-privacy">Your file never leaves this computer. The reader runs here, in your browser.</p>
      </div>
    </section>
  );
}
