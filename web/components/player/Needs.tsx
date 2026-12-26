"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Crop } from "@/lib/pdf";
import type { Reading } from "@/lib/types";
import { guessOf, whyText } from "@/lib/readings";
import { KEPT_NEED, TAGGED_NEED } from "./copy";
import { Marks } from "./Marks";
import { plain } from "./plain";
import { Quick, QUICK_FROM } from "./Quick";

export interface NeedsProps {
  items: Reading[];
  answers: Record<string, string>;
  crops: Record<string, Crop>;
  /** answered pieces the engine found no safe place for in the page's own tags: those words are in the web copy only */
  webOnlyIds: string[];
  /** of those, the ones the file already had words for */
  keptIds: string[];
  /** pieces whose picture could not be cut out */
  noPicture: string[];
  onHear: (text: string) => void;
  onHush: () => void;
  /** `guess` = my own guess was taken as it is, so it still follows the fraction setting */
  onAnswer: (id: string, text: string | null, guess?: boolean) => void;
  /** my guesses are being gone through one at a time, in the place of the list */
  quick: boolean;
  /** a new number starts the round again from the first open guess */
  quickRun: number;
  onQuick: (on: boolean) => void;
  onLive: (text: string) => void;
  onJump: (id: string) => void;
}

/** How many of my guesses nobody has looked at yet. */
export const openGuesses = (items: Reading[], answers: Record<string, string>) => items.filter((r) => !answers[r.id] && guessOf(r)).length;

/** Every "Can't tell": shown, never hidden, never guessed silently. The teacher hears the guess, then picks or types. */
export function Needs({ items, answers, crops, noPicture, webOnlyIds, keptIds, onHear, onHush, onAnswer, quick, quickRun, onQuick, onLive, onJump }: NeedsProps) {
  // where the keyboard goes once the list is back: the button it was on is gone by then
  const goTo = useRef("");
  useEffect(() => {
    if (quick || !goTo.current) return;
    onJump(goTo.current);
    goTo.current = "";
  }, [quick, onJump]);
  if (!items.length) return null;
  const left = items.filter((r) => !answers[r.id]).length;
  const guesses = openGuesses(items, answers);
  return (
    <section className="pl-needs" aria-labelledby="pl-needs-title" data-testid="needs">
      <h2 id="pl-needs-title" className="pl-h2" tabIndex={-1}>
        {/* only the pieces I asked about, never "all": nobody checked the ones I read by myself */}
        {left ? `${left} ${left === 1 ? "piece" : "pieces"} of math I can't tell` : `${items.length} ${items.length === 1 ? "piece" : "pieces"} of math checked by you`}
      </h2>
      <p className="pl-sub">
        {left ? <>I couldn&apos;t be sure how {items.length === 1 ? "this one is" : "these are"} said, {guesses ? "so please check my guess." : "so please type the words."}</> : "Said the way you chose."}
      </p>
      {quick ? (
        <Quick
          key={quickRun}
          items={items}
          answers={answers}
          crops={crops}
          noPicture={noPicture}
          onHear={onHear}
          onHush={onHush}
          onAnswer={onAnswer}
          onLive={onLive}
          onClose={(why, took) => {
            onHush();
            const open = left - Number(took); // the answer just given is not in `left` yet
            goTo.current = open === 0 ? "pl-finish-title" : "pl-needs-title";
            if (why === "end") onLive(`${took ? "Done. " : ""}That was my last guess.${open ? ` ${open} ${open === 1 ? "piece" : "pieces"} still open.` : ""}`);
            onQuick(false);
          }}
        />
      ) : (
        <>
          {guesses >= QUICK_FROM && (
            <div className="pl-need-actions">
              <button type="button" className="pl-btn" onClick={() => onQuick(true)} data-testid="quick-start">
                Check my {guesses} guesses one by one
              </button>
              <button type="button" className="pl-btn-quiet" onClick={() => onJump("pl-finish-title")} data-testid="needs-finish">
                Go to the downloads
              </button>
            </div>
          )}
          <ol className="pl-need-list">
            {items.map((r) => (
              <Need key={r.id} r={r} answer={answers[r.id]} crop={crops[r.id]} noShow={!crops[r.id] && noPicture.includes(r.id)} webOnly={webOnlyIds.includes(r.id)} kept={keptIds.includes(r.id)} onHear={onHear} onAnswer={onAnswer} />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

const HEADER_PX = 96; // the site header covers this much of the top of the screen

function Need({ r, answer, crop, noShow, webOnly, kept, onHear, onAnswer }: { r: Reading; answer?: string; crop?: Crop; noShow: boolean; webOnly: boolean; kept: boolean; onHear: (t: string) => void; onAnswer: NeedsProps["onAnswer"] }) {
  const [typed, setTyped] = useState("");
  const inputId = `pl-type-${r.id}`;
  const card = useRef<HTMLLIElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  // the box grows with the words, so a long sentence is never cut off
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [typed, answer]);
  // the card gets shorter once it is answered: on a phone that would leave the new words above the screen
  const said = useRef<HTMLParagraphElement>(null);
  const justAnswered = useRef(false);
  useLayoutEffect(() => {
    if (!justAnswered.current) return;
    justAnswered.current = false;
    if (said.current && said.current.getBoundingClientRect().top < HEADER_PX) card.current?.scrollIntoView({ block: "center", behavior: "auto" });
  }, [answer]);
  /** The button just pressed goes away with the answer, so the keyboard waits on the card instead of getting lost. */
  const answerWith = (text: string | null, guess = false) => {
    card.current?.focus({ preventScroll: true });
    justAnswered.current = true;
    onAnswer(r.id, text, guess);
  };
  const words = plain(typed);
  // I am not sure of my guess, so nothing is pushed until you type: then your words are the main button
  const guess = guessOf(r);
  const useMine = !words && !!guess;
  return (
    <li ref={card} className="pl-need" data-done={answer ? true : undefined} id={`pl-need-${r.id}`} data-testid="need" tabIndex={-1}>
      <p className="pl-need-tag">{answer ? `Done, page ${r.page}` : `Can't tell, page ${r.page}`}</p>
      <div className="pl-need-crop">
        {crop ? (
          <Marks crop={crop} page={r.page} />
        ) : (
          <span>{noShow ? `I couldn't show this one. Look at page ${r.page} of your file.` : `Page ${r.page}`}</span>
        )}
      </div>
      {answer ? (
        <>
          <p ref={said} className="pl-need-words">
            <span>It will say:</span> <strong>{answer}</strong>
          </p>
          {webOnly && <p className="pl-need-why">{kept ? KEPT_NEED : TAGGED_NEED}</p>}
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
          <p className="pl-need-words">
            <span>{guess ? "My guess:" : "I don't have a guess for this one."}</span> {guess && <strong>{guess}</strong>}
          </p>
          <p className="pl-need-why">{whyText(r)}</p>
          <form
            className="pl-need-type"
            onSubmit={(e) => {
              e.preventDefault();
              if (words) answerWith(words); // Enter in an empty box never takes my guess by accident
            }}
          >
            <label htmlFor={inputId}>{guess ? "Not right? Type how it should be said" : "Type how it should be said"}</label>
            <div className="pl-need-row">
              <textarea
                ref={box}
                id={inputId}
                rows={1}
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }}
                placeholder="Type the words here"
                autoComplete="off"
                spellCheck={false} // some spell checkers send what is typed to a company
                enterKeyHint="done"
                data-typed={words ? true : undefined}
                data-testid="type-answer"
              />
              <button type="button" className="pl-btn-quiet" disabled={!words && !guess} onClick={() => onHear(words || guess)} data-testid={useMine ? "hear-guess" : "hear-typed"}>
                {useMine ? "Hear my guess" : "Hear your words"}
              </button>
              <button
                type={useMine ? "button" : "submit"}
                className={useMine ? "pl-btn-quiet" : "pl-btn"}
                disabled={!words && !guess}
                onClick={useMine ? () => answerWith(guess, true) : undefined}
                data-testid={useMine ? "use-guess" : "done-typed"}
              >
                {useMine ? "Use my guess" : "Use your words"}
              </button>
            </div>
          </form>
        </>
      )}
    </li>
  );
}
