"use client";
import type { FractionStyle } from "@/lib/types";
import { pageList } from "./reading";
import type { Standing } from "./report";

export interface FinishProps {
  now: Standing;
  /** pages in the file */
  count: number;
  /** some pages have not been read yet */
  reading: boolean;
  /** the reader is done with every page, so the PDF is being written */
  writing: boolean;
  fixReady: boolean;
  fixError: string | null;
  style: FractionStyle;
  onStyle: (s: FractionStyle) => void;
  onPdf: () => void;
  onWeb: () => void;
  onAgain: () => void;
}

const KIND_WORD: Record<string, string> = { table: "a table", diagram: "a drawing", picture: "a picture" };

/** One plain sentence that says where the page stands. */
export function statement(found: number, left: number, pages = 1): string {
  if (found === 0) return pages > 1 ? "I found no math to read in this file." : "I found no math to read on this page.";
  if (left > 0) return left === 1 ? "One piece of math still needs you." : `${left} pieces of math still need you.`;
  if (pages > 1) return "Every piece of math I found reads out loud now.";
  return found === 1 ? "The math on this page reads out loud now." : "Every piece of math on this page reads out loud now.";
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

/** The plain count, the two downloads, and every page I could not fix, said plainly. */
export function Finish(p: FinishProps) {
  const s = p.now;
  // Nothing could go into the PDF (most often: it came with its own reading tags). Then the words live in the web copy only.
  const webOnly = s.read > 0 && s.inPdf === 0;
  const someWebOnly = s.inPdf > 0 && s.inPdf < s.read;
  const say = p.reading ? "I'm still reading this file." : webOnly && s.left === 0 ? "Every piece of math I found reads out loud in the web copy." : statement(s.found, s.left, p.count);
  const notes = s.picture.length + s.failed.length + s.notFixed.length + s.drawings.length + s.tagged.length > 0;
  return (
    <section className="pl-finish" aria-labelledby="pl-finish-title" data-testid="finish">
      <div className="pl-band">
        <p className="pl-band-title">Take it with you</p>
        <h2 id="pl-finish-title" className="pl-band-say" tabIndex={-1}>
          {say}
        </h2>
        <p className="pl-count" data-testid="count">
          <span className="pl-stat">
            <span className="pl-count-n tnum">{s.found}</span> pieces found<span className="pl-sep">,</span>
          </span>{" "}
          <span className="pl-stat">
            <span className="pl-count-n tnum">{s.read}</span> read out loud<span className="pl-sep">,</span>
          </span>{" "}
          <span className="pl-stat" data-left={s.left > 0 || undefined}>
            <span className="pl-count-n tnum">{s.left}</span> left for you<span className="pl-sep">.</span>
          </span>
        </p>
        <div className="pl-downloads">
          {webOnly && !p.reading ? (
            <button type="button" className="pl-btn pl-btn-big" onClick={p.onWeb} data-testid="download-web">
              Download the web copy
            </button>
          ) : (
            <>
              <button type="button" className="pl-btn pl-btn-big" onClick={p.onPdf} disabled={!p.fixReady} data-testid="download-pdf">
                Download the fixed PDF
              </button>
              <button type="button" className="pl-btn-quiet pl-btn-big" onClick={p.onWeb} disabled={p.reading} data-testid="download-web">
                Web copy
              </button>
            </>
          )}
        </div>
      </div>
      {!p.fixReady && !p.fixError && !webOnly && (
        <p className="pl-sub" data-testid="fix-wait">
          {p.writing ? "Writing the fixed PDF…" : "The fixed PDF is ready soon after I finish reading."}
        </p>
      )}
      {p.fixError && !webOnly && (
        <p className="pl-warn" role="alert">
          {p.fixError}
        </p>
      )}

      {notes && !p.reading && (
        <ul className="pl-notes" data-testid="report-notes">
          {s.allTagged && (
            <li data-testid="note-tagged">
              This PDF came with its own reading tags, and I don&apos;t write over those yet. So I can&apos;t put the math into this PDF.{" "}
              {s.left === 0 ? "The web copy has all of it." : `The web copy has the ${s.read} that ${s.read === 1 ? "reads" : "read"} out loud, and marks the ${s.left} I can't tell.`}
            </li>
          )}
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
          {s.drawings.map((d) => (
            <li key={`dr-${d.page}`} data-testid="note-drawing">
              Page {d.page} has {drawingWords(d.kinds)} I did not read. A person needs to describe {them(d.kinds.length)}.
            </li>
          ))}
        </ul>
      )}

      <div className="pl-after">
        <fieldset className="pl-style">
          <legend>Fractions are said like</legend>
          {(
            [
              ["teacher", "four fourths"],
              ["over", "four over four"],
            ] as const
          ).map(([v, label]) => (
            <label key={v} className="pl-style-opt" data-on={p.style === v || undefined}>
              <input type="radio" name="pl-style" value={v} checked={p.style === v} onChange={() => p.onStyle(v)} data-testid={`style-${v}`} />
              {label}
            </label>
          ))}
        </fieldset>

        <button type="button" className="pl-btn-quiet" onClick={p.onAgain} data-testid="again">
          Try another worksheet
        </button>
        <p className="pl-privacy">Your file never leaves this computer. The reader runs here, in your browser.</p>
      </div>
    </section>
  );
}
