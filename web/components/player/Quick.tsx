"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Crop } from "@/lib/pdf";
import type { Reading } from "@/lib/types";
import { guessOf, whyText } from "@/lib/readings";
import { Marks } from "./Marks";
import type { NeedsProps } from "./Needs";

/** From this many guesses on, going through them one at a time beats a long list. */
export const QUICK_FROM = 3;
/** A press this soon after a new piece came up was meant for the one before it (a double click, a shaky hand). */
const TOO_SOON_MS = 300;
const HEADER_PX = 96; // the site header covers this much of the top of the screen
const EDGE_PX = 12; // room under the buttons

interface QuickProps {
  items: Reading[];
  answers: Record<string, string>;
  crops: Record<string, Crop>;
  onHear: (text: string) => void;
  onAnswer: NeedsProps["onAnswer"];
  /** said politely to a screen reader */
  onLive: (text: string) => void;
  /** "end" = that was the last piece of the round, and `took` says if it was answered just now */
  onClose: (why: "list" | "end", took: boolean) => void;
}

/** My guesses, one at a time: the picture, what I think it says, and one press for "Right". Each one has to be on the screen
 *  before it can be taken, one press takes one, and there is no way to take them all. */
export function Quick({ items, answers, crops, onHear, onAnswer, onLive, onClose }: QuickProps) {
  // the round is fixed when it starts, so "3 of 80" never moves under the teacher
  const [round] = useState(() => items.filter((r) => !answers[r.id] && guessOf(r)).map((r) => r.id));
  const [at, setAt] = useState(0);
  const [typed, setTyped] = useState<string | null>(null); // null = not changing it
  const [drawn, setDrawn] = useState(""); // the piece whose picture is on the screen
  const drawnAt = useRef(0);
  const panel = useRef<HTMLDivElement>(null);
  const right = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const buttonsWere = useRef<number | null>(null);

  const byId = new Map(items.map((r) => [r.id, r]));
  const r = byId.get(round[at]); // gone if a person put this math into words another way meanwhile
  const answer = r && answers[r.id];
  const words = r ? answer || guessOf(r) : "";
  const crop = r && crops[r.id];
  const canTake = !!r && !!words && drawn === r.id;
  const changing = typed !== null;
  const mine = (typed ?? "").replace(/\s+/g, " ").trim();

  const wordsAt = (k: number) => {
    const next = byId.get(round[k])!;
    const say = answers[next.id];
    return `Guess ${k + 1} of ${round.length}, page ${next.page}. ${say ? `It will say: ${say}` : guessOf(next)}.`;
  };
  /** On to another piece, or out at the end. `did` = what just happened to this one. */
  const go = (by: 1 | -1, did: string, took = false) => {
    let k = at + by;
    while (k >= 0 && k < round.length && !byId.has(round[k])) k += by;
    if (k < 0) return;
    if (k >= round.length) return onClose("end", took);
    buttonsWere.current = changing ? null : (right.current?.getBoundingClientRect().top ?? null);
    setTyped(null);
    setAt(k);
    onLive(`${did} ${wordsAt(k)}`);
  };

  /** The picture is what the guess is checked against, so it has to be in sight, not only on the page. */
  const pictureInSight = () => {
    const b = panel.current?.querySelector("img")?.getBoundingClientRect();
    return !!b && b.top + b.height / 2 > HEADER_PX && b.top + b.height / 2 < window.innerHeight;
  };
  /** The card from its top, or, when a long guess would leave "Right" below a small screen, as far down as shows both. */
  const showPanel = () => {
    panel.current?.scrollIntoView({ block: "start", behavior: "instant" });
    const [pic, btn] = [panel.current?.querySelector(".pl-need-crop"), right.current].map((el) => el?.getBoundingClientRect());
    if (pic && btn && btn.bottom > window.innerHeight - EDGE_PX) window.scrollBy({ top: Math.min(btn.bottom - window.innerHeight + EDGE_PX, pic.top - HEADER_PX), behavior: "instant" });
  };

  const takeIt = () => {
    if (!r || !canTake || performance.now() - drawnAt.current < TOO_SOON_MS) return;
    if (!pictureInSight()) return showPanel();
    if (answer) return go(1, "Kept.");
    onAnswer(r.id, words, true);
    go(1, "Right.", true);
  };
  const change = () => {
    setTyped(words);
    onLive("Type how it should be said.");
  };
  const takeMine = () => {
    if (!r || !mine) return;
    onAnswer(r.id, mine);
    go(1, `Done. It will say: ${mine}.`, !answer);
  };

  // the keyboard waits on "Right" for each new piece, and on the words when they are being changed
  useLayoutEffect(() => {
    if (changing) {
      box.current?.focus();
      box.current?.select();
      return;
    }
    const was = buttonsWere.current;
    buttonsWere.current = null;
    right.current?.focus({ preventScroll: true });
    // a longer guess would push the buttons down: the page moves instead, so they stay under the finger
    if (was !== null && right.current) window.scrollBy({ top: right.current.getBoundingClientRect().top - was, behavior: "instant" });
    const pic = panel.current?.querySelector(".pl-need-crop")?.getBoundingClientRect();
    if (was === null || !pic || pic.top < 0 || pic.bottom > window.innerHeight) showPanel(); // unless the picture went out of sight
  }, [at, changing]);
  // the box grows with the words, so a long sentence is never cut off
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [typed]);
  useEffect(() => {
    if (round.length) onLive(`Checking my guesses, one at a time. ${wordsAt(0)}`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onKey = (e: React.KeyboardEvent) => {
    // a key held down takes nothing: it would run through pieces nobody saw
    if (e.repeat && (e.key === "Enter" || e.key === " ") && !(e.target instanceof HTMLTextAreaElement)) return e.preventDefault();
    if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || e.nativeEvent.isComposing) return;
    if (changing) {
      if (e.key !== "Escape") return;
      e.preventDefault();
      setTyped(null);
      return;
    }
    const act = { c: change, s: () => go(1, "Skipped."), b: () => go(-1, "Back."), escape: () => onClose("list", false) }[e.key.toLowerCase()];
    if (!act) return;
    e.preventDefault();
    act();
  };

  const long = words.length > 60 || undefined;
  return (
    <div ref={panel} className="pl-need pl-quick" role="group" aria-labelledby="pl-quick-title" data-done={answer ? true : undefined} data-testid="quick" onKeyDown={onKey}>
      <h3 id="pl-quick-title" className="pl-need-tag" data-testid="quick-at">
        Guess {at + 1} of {round.length}
        {r ? `, page ${r.page}` : ""}
      </h3>
      <div className="pl-need-crop">
        {crop && r ? (
          <Marks
            key={r.id}
            crop={crop}
            page={r.page}
            onDrawn={() => {
              drawnAt.current = performance.now();
              setDrawn(r.id);
            }}
          />
        ) : (
          <span>{r ? `Getting the picture from page ${r.page}…` : "You put this one into words already."}</span>
        )}
      </div>
      {changing ? (
        <form
          className="pl-need-type"
          onSubmit={(e) => {
            e.preventDefault();
            takeMine();
          }}
        >
          <label htmlFor="pl-quick-words">Type how it should be said</label>
          <div className="pl-need-row">
            <textarea
              ref={box}
              id="pl-quick-words"
              rows={1}
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              onKeyDown={(e) => {
                if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
                e.preventDefault();
                if (!e.repeat) e.currentTarget.form?.requestSubmit();
              }}
              autoComplete="off"
              spellCheck={false} // some spell checkers send what is typed to a company
              enterKeyHint="next"
              data-testid="quick-words"
            />
            <button type="submit" className="pl-btn" disabled={!mine} data-testid="quick-use">
              Use your words
            </button>
            <button type="button" className="pl-btn-quiet" onClick={() => setTyped(null)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          <p className="pl-need-words" data-long={long}>
            <span>{answer ? "It will say:" : "My guess:"}</span> <strong data-testid="quick-guess">{words}</strong>
          </p>
          <div className="pl-need-actions">
            <button ref={right} type="button" className="pl-btn" aria-disabled={!canTake || undefined} onClick={takeIt} data-testid="quick-right">
              Right
            </button>
            <button type="button" className="pl-btn-quiet" disabled={!r} aria-keyshortcuts="c" onClick={change} data-testid="quick-change">
              Change
            </button>
            <button type="button" className="pl-btn-quiet" aria-keyshortcuts="s" onClick={() => go(1, "Skipped.")} data-testid="quick-skip">
              Skip
            </button>
            <button type="button" className="pl-btn-quiet" disabled={at === 0} aria-keyshortcuts="b" onClick={() => go(-1, "Back.")} data-testid="quick-back">
              Back
            </button>
            <button type="button" className="pl-btn-quiet" disabled={!words} onClick={() => onHear(words)} data-testid="quick-hear">
              Hear it
            </button>
            <button type="button" className="pl-btn-quiet" onClick={() => onClose("list", false)} data-testid="quick-list">
              Show the list
            </button>
          </div>
          {r && !answer && <p className="pl-need-why">{whyText(r)}</p>}
          <p className="pl-need-why pl-quick-keys">With a keyboard: Enter for Right, C to change it, S to skip, B to go back.</p>
        </>
      )}
    </div>
  );
}
