"use client";
import { Fragment } from "react";
import { ButtonIcon } from "@/components/Icon";
import type { FractionStyle } from "@/lib/types";
import { keptBefore, spokenBefore, STAYS, taggedPage, taggedWords } from "./copy";
import { pageList } from "./reading";
import type { Standing } from "./report";
import { unreadNote } from "./unread";
import { tileStray, type Example, type Part } from "./script";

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
  /** ", 40%" while the reader itself is still on its way */
  coming: string;
  fixReady: boolean;
  fixError: string | null;
  /** one line of this file, before and after */
  example: Example | null;
  style: FractionStyle;
  onStyle: (s: FractionStyle) => void;
  /** what was said when this file was saved, while it is still the one on the screen */
  saved: string | null;
  onPdf: () => void;
  onWeb: () => void;
  onAgain: () => void;
  /** the math added by hand: its own list, apart from what I found */
  added: React.ReactNode;
  /** my guesses nobody has looked at yet */
  guesses: number;
  /** take the teacher to the pieces that are still open */
  onCheck: () => void;
}

const KIND_WORD: Record<string, string> = { table: "a table", diagram: "a drawing", picture: "a picture" };

/** The pages a person still has to look at: pictures, pages I could not read, drawings nobody has described, and spots with no letters. */
export function pagesToCheck(s: Pick<Standing, "picture" | "failed" | "drawings" | "unread">): number[] {
  return [...new Set([...s.picture, ...s.failed, ...s.drawings.map((d) => d.page), ...s.unread.map((u) => u.page)])].sort((a, b) => a - b);
}

/** How many spots I can't read, in the whole file. */
export const unreadSpots = (s: Pick<Standing, "unread">) => s.unread.reduce((n, u) => n + u.spots, 0);

/** One plain line that says what is done and what still needs a person. `check` = pages a person still has to look at,
 *  `unread` = spots I can't read: with those left, never a word that sounds like all of it is done. */
export function statement(found: number, left: number, pages = 1, check = 0, where = "in the fixed PDF", unread = 0): string {
  const people = `Check ${check === 1 ? "one page" : `${check} pages`} by hand.`;
  if (found === 0) {
    if (check > 0) return `I found no math I could read. ${people}`;
    return pages > 1 ? "I found no math to read in this file." : "I found no math to read on this page.";
  }
  if (left > 0) {
    const math = left === 1 ? "one piece of math" : `${left} pieces of math`;
    return `I can't tell ${math} yet.${check > 0 ? ` ${people}` : ""}`;
  }
  const done = `is in words ${where}`; // not "now": the page may be playing what the file says today
  const more = `I can’t read ${unread.toLocaleString("en-US")} more ${unread === 1 ? "spot" : "spots"}.`;
  if (unread > 0) return `The ${found === 1 ? "one piece" : `${found} pieces`} of math I could read ${found === 1 ? done : done.replace("is", "are")}. ${more}`;
  const all = `${found === 1 ? "The one" : "Every"} piece of math I found ${done}.`; // found, never "all": I can miss some
  return check > 0 ? `${all} ${people}` : all;
}

/** All the math in here was added by hand. */
export function addedStatement(added: number, check: number, webOnly: boolean): string {
  const done = `The math you added is in ${webOnly ? "the web copy" : "the fixed PDF"}.`;
  return check > 0 ? `${done} Check ${check === 1 ? "one page" : `${check} pages`} by hand.` : done;
}

/** The big line on the finish. With math in the file and no words in the PDF, that comes first, before anything that sounds done. */
export function finishSay(s: Standing, on: SayOn): string {
  const say = whatIsDone(s, on);
  if (on.reading || on.fixError || s.pending || s.found + s.added === 0 || wordsInPdf(s)) return say;
  // a page with its own tags can hold words from before (a file I fixed once already): then I only speak for what I put in
  return `${s.tagged.length ? "I put no new words" : "No words are"} in the PDF${s.left > 0 ? " yet" : ""}. ${say}`;
}

type SayOn = { reading: boolean; fixReady: boolean; fixError: string | null; count: number; check: number; noPdf: boolean };

/** `noPdf`: the web copy is all there is to save. */
function whatIsDone(s: Standing, on: SayOn): string {
  if (on.reading) return "I'm still reading this file.";
  // all the math in here is what a person added: I found none, or theirs stands in for all I could not tell
  const allYours = s.added > 0 && s.found === s.replaced;
  // the same for theirs in the place of one I could not tell: only the writer knows if it fits
  const theirsWait = !on.fixReady && s.left === 0 && (allYours || s.replaced > 0);
  if ((s.pending || theirsWait) && !on.fixError) return "I'm writing the math into your PDF.";
  const someAddedWebOnly = s.addedInPdf < s.added;
  if (allYours) return addedStatement(s.added, on.check, on.noPdf || someAddedWebOnly);
  // a piece I could not tell is only in the PDF if the added one that stands in for it is
  const web = on.noPdf || s.inPdf < s.read || (s.replaced > 0 && someAddedWebOnly);
  return statement(s.found, s.left, on.count, on.check, web ? "in the web copy" : undefined, unreadSpots(s));
}

/** Did I put any words in it myself? Ones the file already had don't count. */
const wroteAny = (s: Pick<Standing, "inPdf" | "addedInPdf">) => s.inPdf + s.addedInPdf > 0;

/** Has the PDF any words for the math in it, mine or its own? Not while every piece is one I can't tell: then it is the same file with nothing new to hear. */
const wordsInPdf = (s: Pick<Standing, "inPdf" | "addedInPdf" | "spoken" | "openSpoken" | "kept">) => wroteAny(s) || s.spoken + s.openSpoken + s.kept.length > 0;

/** What was just saved, on the screen and for a screen reader. "Fixed" only when I put words in it. */
export function savedSay(what: "pdf" | "web", s: Pick<Standing, "inPdf" | "addedInPdf">): string {
  const file = what === "web" ? "Web copy saved." : wroteAny(s) ? "Fixed PDF saved." : "PDF saved, but I put no new math words in it.";
  return `${file} Check your downloads.`;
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

/** Math that went into the web copy only, page by page. More than one page folds into one line with the pages behind it. */
function LeftOut({ now }: { now: Pick<Standing, "allTagged" | "tagLeft" | "kept" | "notFixed"> }) {
  // the ones that keep their old words have their own line
  const left = now.allTagged ? [] : now.tagLeft.map((t) => ({ page: t.page, pieces: t.ids.filter((id) => !now.kept.includes(id)).length })).filter((t) => t.pieces > 0);
  const rows = [
    ...left.map((t) => ({ page: t.page, pieces: t.pieces, id: "note-tagged", say: taggedPage(t.page, t.pieces) })),
    ...now.notFixed.map((n) => ({ page: n.page, pieces: n.pieces, id: "note-not-fixed", say: `Page ${n.page}: I could not put ${n.pieces} ${n.pieces === 1 ? "piece" : "pieces"} of math into the PDF. The web copy still has ${them(n.pieces)}.` })),
  ].sort((a, b) => a.page - b.page);
  const list = rows.map((r) => (
    <li key={`${r.id}-${r.page}`} data-testid={r.id}>
      {r.say}
    </li>
  ));
  const pages = new Set(rows.map((r) => r.page)).size;
  if (pages < 2) return <>{list}</>;
  return (
    <li data-testid="note-left-out">
      On {pages} pages, some math is in the web copy only: {rows.reduce((n, r) => n + r.pieces, 0)} pieces.
      <details className="pl-left-out">
        <summary>Show the pages</summary>
        <ul>{list}</ul>
      </details>
    </li>
  );
}

const them = (n: number) => (n === 1 ? "it" : "them");

/** Where the drawings nobody has described are, in one line however many pages have them. */
export function drawingNote(ds: Standing["drawings"]): string {
  const kinds = ds.flatMap((d) => d.kinds);
  return `${pageList(ds.map((d) => d.page))} ${ds.length === 1 ? "has" : "have"} ${drawingWords(kinds)} I did not read. Check ${them(kinds.length)} by hand.`;
}

/** The big line in two sizes: what is done, then (smaller, on its own line) what still needs a person. */
export function splitSay(say: string): [string, string] {
  const at = say.indexOf(". ");
  return at < 0 ? [say, ""] : [say.slice(0, at + 1), say.slice(at + 2)];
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
            {i > 0 && (!p.math && GLUED.test(p.text) ? "\u00a0" : " ")}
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
  // Nothing could go into the PDF (for one: its own reading tags had no safe place for it). Then the words live in the web copy only.
  const webOnly = s.read + s.added > 0 && !wroteAny(s) && s.spoken === 0;
  const none = !p.reading && s.found + s.added === 0;
  const noPdf = webOnly || (!p.reading && !!p.fixError); // the web copy is all there is to save
  const someWebOnly = !noPdf && !s.allTagged && s.inPdf + s.spoken < s.read; // allTagged says it in its own words
  const check = p.reading ? [] : pagesToCheck(s);
  // nothing in the PDF and pieces still open: the way on is to answer them, so that is the main button and the downloads step back
  const answerFirst = !p.reading && !p.fixError && !s.pending && s.left > 0 && !wordsInPdf(s);
  const say = finishSay(s, { ...p, check: check.length, noPdf });
  const [lead, rest] = splitSay(say);
  // "0 can't tell" over a list of pages to check reads as "all done": the pages get their own number instead
  const showLeft = s.left > 0 || check.length === 0;
  // once the PDF is written its own report says how many went in
  const showInPdf = !p.reading && !s.pending && s.read > 0;
  const x = p.reading ? null : p.example;
  const inWebOnly = !!x && (noPdf || s.spoken > 0 || s.tagLeft.some((n) => n.page === x.page) || s.notFixed.some((n) => n.page === x.page));
  const notes = s.picture.length + s.failed.length + s.notFixed.length + s.drawings.length + s.unread.length + (s.allTagged ? 0 : s.tagLeft.length) + s.spoken + s.openSpoken > 0 || someWebOnly;
  return (
    <section className="pl-finish" aria-labelledby="pl-finish-title" data-testid="finish">
      <div className="pl-band on-deep">
        <div className="pl-band-top">
          <div className="pl-band-lead">
            <h2 id="pl-finish-title" className="pl-band-say" tabIndex={-1}>
              {lead}
              {rest && (
                <>
                  {" "}
                  <span className="pl-band-rest">{rest}</span>
                </>
              )}
            </h2>
            {!p.reading && (
              <p className="pl-band-note" data-testid="can-miss">
                I can miss some. Please look before you hand this out.
              </p>
            )}
          </div>
          <p className="pl-count" data-testid="count" data-n={2 + Number(showInPdf) + Number(showLeft) + Number(check.length > 0)}>
            {/* what I read on the first row, what went into the PDF on the second: so equal numbers don't run together */}
            <span className="pl-stat">
              <span className="pl-count-n tnum">{s.found}</span> {s.found === 1 ? "piece" : "pieces"} found<span className="pl-sep">,</span>
            </span>{" "}
            {showLeft && (
              <>
                <span className="pl-stat" data-left={s.left > 0 || undefined}>
                  <span className="pl-count-n tnum">{s.left}</span> can&apos;t tell<span className="pl-sep">,</span>
                </span>{" "}
              </>
            )}
            <span className="pl-stat">
              <span className="pl-count-n tnum">{s.read}</span> put into words<span className="pl-sep">{showInPdf || check.length ? "," : "."}</span>
            </span>
            {showInPdf && (
              <>
                {" "}
                <span className="pl-stat" data-testid="count-pdf">
                  <span className="pl-count-n tnum">{noPdf ? 0 : s.inPdf}</span> {s.spoken + s.kept.length > 0 ? "new " : ""}in the {noPdf ? "PDF" : "fixed PDF"}<span className="pl-sep">{check.length ? "," : "."}</span>
                </span>
              </>
            )}
            {check.length > 0 && (
              <>
                {" "}
                <span className="pl-stat" data-left data-testid="count-check">
                  <span className="pl-count-n tnum">{check.length}</span> {check.length === 1 ? "page" : "pages"} to check by hand<span className="pl-sep">.</span>
                </span>
              </>
            )}
          </p>
          {s.added > 0 && (
            <p className="pl-count-added" data-testid="count-added">
              <span className="tnum">{s.added}</span> more added by you
            </p>
          )}
        </div>
        {s.allTagged && !p.reading && (
          <p className="pl-band-note" data-testid="note-tagged">
            {taggedWords(s.read, s.left, s.addedInPdf, unreadSpots(s))}
          </p>
        )}
        {x && (
          <div className="pl-pair" role="group" aria-label={`One line from page ${x.page}, before and after`} data-testid="pair">
            <Sentence label="The file said" parts={tileStray(x)} />
            <Sentence label={inWebOnly ? "The web copy says" : "It says now"} parts={x.says} now />
          </div>
        )}
        <div className="pl-downloads">
          {answerFirst && (
            <button type="button" className="btn light" onClick={p.onCheck} data-testid="finish-needs">
              {p.guesses > 0 ? `Check my ${p.guesses === 1 ? "guess" : "guesses"}` : `Answer the ${s.left === 1 ? "one" : s.left} I can't tell`}
              <ButtonIcon name="arrow" />
            </button>
          )}
          {none ? (
            <button type="button" className="btn light" onClick={p.onAgain} data-testid="again">
              Try another worksheet
              <ButtonIcon name="arrow" />
            </button>
          ) : noPdf && !p.reading ? (
            <button type="button" className={answerFirst ? "pl-btn-quiet pl-btn-big" : "btn light"} onClick={p.onWeb} disabled={p.rereading} data-testid="download-web">
              Download the web copy
              {!answerFirst && <ButtonIcon name="down" />}
            </button>
          ) : (
            <>
              <button type="button" className={answerFirst ? "pl-btn-quiet pl-btn-big" : "btn light"} onClick={p.fixReady ? p.onPdf : undefined} aria-disabled={!p.fixReady || undefined} aria-describedby={p.fixReady ? undefined : "pl-fix-wait"} data-testid="download-pdf">
                {answerFirst || (p.fixReady && !wroteAny(s)) ? "Download the PDF" : "Download the fixed PDF"}
                {!answerFirst && <ButtonIcon name="down" />}
              </button>
              <button type="button" className="pl-btn-quiet pl-btn-big" onClick={p.onWeb} disabled={p.reading || p.rereading} data-testid="download-web">
                Web copy
              </button>
              {/* one small line under the buttons: the wait, then what the words in the file can and can't do */}
              {!p.fixReady ? (
                <p id="pl-fix-wait" className="pl-wait" data-testid="fix-wait">
                  {p.writing ? (answerFirst ? "Writing the PDF…" : "Writing the fixed PDF…") : `The ${answerFirst ? "" : "fixed "}PDF is ready soon after I finish reading.${p.coming && ` Getting the reader${p.coming}.`}`}
                </p>
              ) : wroteAny(s) ? (
                <p className="pl-wait" data-testid="not-every-program">
                  The words are in the PDF. VoiceOver in Preview gives them. Other programs may not pass them on.
                </p>
              ) : (
                <p className="pl-wait" data-testid="no-words-yet">
                  I put no new math words in this PDF.{s.left > s.openSpoken && " The pieces you answer go in where they fit."}
                </p>
              )}
            </>
          )}
          {p.saved && (
            <p className="pl-saved" data-testid="saved">
              {p.saved}
            </p>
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
        <p id="pl-style-note">Pick the way you say it in class. Some are read as over either way: fractions over one, like 2/1, and fractions with letters, like x/4. Words you typed stay.</p>
      </fieldset>}

      {p.added}

      {notes && !p.reading && (
        <ul className="pl-notes" data-testid="report-notes">
          {someWebOnly && (
            <li data-testid="note-partly">
              {!s.inPdf ? "" : s.spoken + s.kept.length > 0 ? `I put ${s.inPdf} of the ${s.read} pieces in the fixed PDF.` : `${s.inPdf} of the ${s.read} pieces are in the fixed PDF.`} The web copy has all {s.read}.
            </li>
          )}
          {s.spoken + s.openSpoken > 0 && <li data-testid="note-spoken">{spokenBefore(s.spoken + s.openSpoken, s.spoken + s.openSpoken === s.found, s.openSpoken)}</li>}
          {s.kept.length > 0 && <li data-testid="note-kept">{keptBefore(s.kept.length)}</li>}
          <LeftOut now={s} />
          {s.picture.length > 0 && (
            <li data-testid="note-picture">
              {pageList(s.picture)} {s.picture.length === 1 ? "is a picture" : "are pictures"}. I could not read {them(s.picture.length)}. Check {them(s.picture.length)} by hand.
            </li>
          )}
          {s.failed.length > 0 && (
            <li data-testid="note-failed">
              I could not read {pageList(s.failed).replace("Page", "page")}. Nothing on {s.failed.length === 1 ? "it" : "them"} was changed. Check {them(s.failed.length)} by hand.
            </li>
          )}
          {s.drawings.length > 0 && <li data-testid="note-drawing">{drawingNote(s.drawings)}</li>}
          {s.unread.length > 0 && <li data-testid="note-unread">{unreadNote(s.unread)}</li>}
        </ul>
      )}

      <div className="pl-after">
        {!none && (
          <button type="button" className="pl-btn-quiet" onClick={p.onAgain} data-testid="again">
            Try another worksheet
          </button>
        )}
        <p className="pl-privacy">{STAYS} The reader runs here, in your browser.</p>
      </div>
    </section>
  );
}
