"use client";
import { useRef, useState } from "react";
import type { Reading } from "@/lib/types";
import { whyText } from "@/lib/readings";

export interface NeedsProps {
  items: Reading[];
  answers: Record<string, string>;
  crops: Record<string, string>;
  /** pages that came with someone else's tags: words typed there can only go in the web copy */
  taggedPages: number[];
  onHear: (text: string) => void;
  /** `guess` = my own guess was taken as it is, so it still follows the fraction setting */
  onAnswer: (id: string, text: string | null, guess?: boolean) => void;
}

/** Every "Can't tell": shown, never hidden, never guessed silently. The teacher hears the guess, then picks or types. */
export function Needs({ items, answers, crops, taggedPages, onHear, onAnswer }: NeedsProps) {
  if (!items.length) return null;
  const left = items.filter((r) => !answers[r.id]).length;
  return (
    <section className="pl-needs" aria-labelledby="pl-needs-title" data-testid="needs">
      <h2 id="pl-needs-title" className="pl-h2" tabIndex={-1}>
        {left ? `${left} ${left === 1 ? "piece needs" : "pieces need"} you` : "All checked by you"}
      </h2>
      <p className="pl-sub">I couldn&apos;t be sure how {items.length === 1 ? "this one is" : "these are"} said, so I won&apos;t guess on my own.</p>
      <ol className="pl-need-list">
        {items.map((r) => (
          <Need key={r.id} r={r} answer={answers[r.id]} crop={crops[r.id]} webOnly={taggedPages.includes(r.page)} onHear={onHear} onAnswer={onAnswer} />
        ))}
      </ol>
    </section>
  );
}

function Need({ r, answer, crop, webOnly, onHear, onAnswer }: { r: Reading; answer?: string; crop?: string; webOnly: boolean; onHear: (t: string) => void; onAnswer: NeedsProps["onAnswer"] }) {
  const [typed, setTyped] = useState("");
  const inputId = `pl-type-${r.id}`;
  const card = useRef<HTMLLIElement>(null);
  /** The button just pressed goes away with the answer, so the keyboard waits on the card instead of getting lost. */
  const answerWith = (text: string | null, guess = false) => {
    card.current?.focus({ preventScroll: true });
    onAnswer(r.id, text, guess);
  };
  return (
    <li ref={card} className="pl-need" data-done={answer ? true : undefined} id={`pl-need-${r.id}`} data-testid="need" tabIndex={-1}>
      <div className="pl-need-crop">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {crop ? <img src={crop} alt={`The marks on page ${r.page}, in a frame, with what is printed next to them`} /> : <span>Page {r.page}</span>}
      </div>
      <div className="pl-need-body">
        <p className="pl-need-tag">{answer ? `Done, page ${r.page}` : `Can't tell, page ${r.page}`}</p>
        {answer ? (
          <>
            <p className="pl-need-answer">
              It will say: <strong>{answer}</strong>
            </p>
            {webOnly && <p className="pl-need-why">This page came with its own reading tags, so your words go in the web copy, not in the PDF.</p>}
            <div className="pl-need-actions">
              <button type="button" className="pl-btn-quiet" onClick={() => onHear(answer)} data-testid="hear-answer">
                Hear it
              </button>
              <button type="button" className="pl-btn-quiet" onClick={() => answerWith(null)}>
                Change
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="pl-need-why">{whyText(r)}</p>
            {r.speech ? (
              <p className="pl-need-guess">
                My guess: <strong>{r.speech}</strong>
              </p>
            ) : (
              <p className="pl-need-guess">I don&apos;t have a guess for this one.</p>
            )}
            <div className="pl-need-actions">
              {r.speech && (
                <>
                  <button type="button" className="pl-btn-quiet" onClick={() => onHear(r.speech)} data-testid="hear-guess">
                    Hear my guess
                  </button>
                  <button type="button" className="pl-btn" onClick={() => answerWith(r.speech, true)} data-testid="use-guess">
                    Use my guess
                  </button>
                </>
              )}
            </div>
            <form
              className="pl-need-type"
              onSubmit={(e) => {
                e.preventDefault();
                if (typed.trim()) answerWith(typed.trim());
              }}
            >
              <label htmlFor={inputId}>Or type how it should be said</label>
              <div className="pl-need-row">
                <input id={inputId} value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="three fourths" autoComplete="off" data-testid="type-answer" />
                <button type="button" className="pl-btn-quiet" disabled={!typed.trim()} onClick={() => onHear(typed.trim())} data-testid="hear-typed">
                  Hear it
                </button>
                <button type="submit" className="pl-btn" disabled={!typed.trim()} data-testid="done-typed">
                  Done
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </li>
  );
}
