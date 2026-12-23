"use client";
import type { FractionStyle } from "@/lib/types";
import type { FullReport } from "./report";

export interface FinishProps {
  found: number;
  read: number;
  left: number;
  report: FullReport | null;
  fixReady: boolean;
  fixError: string | null;
  style: FractionStyle;
  styleBusy: boolean;
  onStyle: (s: FractionStyle) => void;
  onPdf: () => void;
  onWeb: () => void;
  onAgain: () => void;
}

const KIND_WORD: Record<string, string> = { table: "a table", diagram: "a drawing", picture: "a picture" };

function pages(ns: number[]): string {
  if (ns.length === 1) return `Page ${ns[0]}`;
  return `Pages ${ns.slice(0, -1).join(", ")} and ${ns[ns.length - 1]}`;
}

/** One plain sentence that says where the page stands. */
export function statement(found: number, left: number): string {
  if (found === 0) return "I found no math to read on this page.";
  if (left === 0) return found === 1 ? "The math on this page reads out loud now." : "Every piece of math on this page reads out loud now.";
  return left === 1 ? "One piece of math still needs you." : `${left} pieces of math still need you.`;
}

/** The plain count, the two downloads, and every page I could not fix, said plainly. */
export function Finish(p: FinishProps) {
  const pic = p.report?.pages_picture_only ?? [];
  const notFixed = p.report?.pages_not_fixed ?? [];
  const drawings = p.report?.pages_with_unread_drawings ?? [];
  return (
    <section className="pl-finish" aria-labelledby="pl-finish-title" data-testid="finish">
      <div className="pl-band">
        <p className="pl-band-title">Take it with you</p>
        <h2 id="pl-finish-title" className="pl-band-say">
          {statement(p.found, p.left)}
        </h2>
        <p className="pl-count" data-testid="count">
          <span className="pl-stat">
            <span className="pl-count-n tnum">{p.found}</span> pieces found<span className="pl-sep">,</span>
          </span>{" "}
          <span className="pl-stat">
            <span className="pl-count-n tnum">{p.read}</span> read out loud<span className="pl-sep">,</span>
          </span>{" "}
          <span className="pl-stat" data-left={p.left > 0 || undefined}>
            <span className="pl-count-n tnum">{p.left}</span> left for you<span className="pl-sep">.</span>
          </span>
        </p>
        <div className="pl-downloads">
          <button type="button" className="pl-btn pl-btn-big" onClick={p.onPdf} disabled={!p.fixReady} data-testid="download-pdf">
            Download the fixed PDF
          </button>
          <button type="button" className="pl-btn-quiet pl-btn-big" onClick={p.onWeb} data-testid="download-web">
            Web copy
          </button>
        </div>
      </div>
      {!p.fixReady && <p className="pl-sub">The fixed PDF is ready as soon as the reader finishes checking this page.</p>}
      {p.fixError && (
        <p className="pl-warn" role="alert">
          {p.fixError}
        </p>
      )}

      {(pic.length > 0 || notFixed.length > 0 || drawings.length > 0) && (
        <ul className="pl-notes" data-testid="report-notes">
          {pic.length > 0 && (
            <li data-testid="note-picture">
              {pages(pic)} {pic.length === 1 ? "is a picture" : "are pictures"}. I could not read {pic.length === 1 ? "it" : "them"}. A person needs to check {pic.length === 1 ? "that page" : "those pages"}.
            </li>
          )}
          {notFixed.map((n) => (
            <li key={`nf-${n.page}`} data-testid="note-not-fixed">
              Page {n.page}: I found {n.formulas} math {n.formulas === 1 ? "piece" : "pieces"} but could not tag {n.formulas === 1 ? "it" : "them"} in the PDF. The web copy still reads {n.formulas === 1 ? "it" : "them"}.
            </li>
          ))}
          {drawings.map((d) => (
            <li key={`dr-${d.page}`} data-testid="note-drawing">
              Page {d.page} has {d.drawings.map((x) => KIND_WORD[x.kind] ?? "a drawing").join(", ")} I did not read. A person needs to describe {d.drawings.length === 1 ? "it" : "them"}.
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
            <input type="radio" name="pl-style" value={v} checked={p.style === v} onChange={() => p.onStyle(v)} disabled={p.styleBusy} data-testid={`style-${v}`} />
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
