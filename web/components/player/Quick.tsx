"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Crop } from "@/lib/pdf";
import type { Reading } from "@/lib/types";
import { guessOf, whyText } from "@/lib/readings";
import { Marks } from "./Marks";
import { plain } from "./plain";
import type { NeedsProps } from "./Needs";

/** From this many guesses on, going through them one at a time beats a long list. */
export const QUICK_FROM = 3;
/** A press this soon after a new piece came up was meant for the one before it (a double click, a shaky hand). */
const TOO_SOON_MS = 300;
const HEADER_PX = 96; // the site header covers this much of the top of the screen
const EDGE_PX = 12; // room under the buttons
const SEEN_PART = 0.75; // this much of the framed math has to show
const SEEN_SCREEN = 0.3; // math taller than a small screen counts as seen when it fills this much of it
const LOOK_FIRST = "Look at the picture first. Then press again.";

interface QuickProps {
  items: Reading[];
  answers: Record<string, string>;
  crops: Record<string, Crop>;
  /** pieces whose picture could not be cut out */
  noPicture: string[];
  onHear: (text: string) => void;
  /** stops what "Hear it" is saying */
  onHush: () => void;
  onAnswer: NeedsProps["onAnswer"];
  /** said politely to a screen reader */
  onLive: (text: string) => void;
  /** "end" = that was the last piece of the round, and `took` says if it was answered just now */
  onClose: (why: "list" | "end", took: boolean) => void;
}

/** The part of the page on the screen right now, also when it is zoomed in with two fingers. */
const screenNow = () => {
  const v = window.visualViewport;
  return v ? { left: v.offsetLeft, top: v.offsetTop, width: v.width, height: v.height } : { left: 0, top: 0, width: window.innerWidth, height: window.innerHeight };
};
const ROWS = 8;
/** Most of it, or a good part of a small screen. With `bare`, only the rows of it that nothing else lies over count. */
const enoughShows = (el: Element, bare = false) => {
  const b = el.getBoundingClientRect();
  const v = screenNow();
  const left = Math.max(b.left, v.left);
  const wide = Math.min(b.right, v.left + v.width) - left;
  const top = Math.max(b.top, v.top);
  const high = Math.min(b.bottom, v.top + v.height) - top;
  if (high <= 0 || wide < Math.min(b.width * SEEN_PART, v.width / 2)) return false;
  let rows = ROWS;
  if (bare)
    for (let k = 0; k < ROWS; k++)
      if ([1, 3, 5].some((x) => !el.parentElement!.contains(document.elementFromPoint(left + (wide * x) / 6, top + (high * (k + 0.5)) / ROWS)))) rows--;
  return (high * rows) / ROWS >= Math.min(b.height * SEEN_PART, v.height * SEEN_SCREEN);
};
// The framed math is looked at in small tiles that touch, so no strip of it can slip through between two looks. Whether
// something lies over it is asked once for each block of tiles, in the middle of the part of the block that shows.
const BLOCK = { rows: 16, cols: 8 };
const ROW_TILES = 2; // in a block, up and down
const COL_TILES = 6; // and side to side
const COLS = BLOCK.cols * COL_TILES;
const TILES = BLOCK.rows * ROW_TILES * COLS;
const rowAt = (b: DOMRect, k: number) => b.top + (b.height * k) / (BLOCK.rows * ROW_TILES);
const colAt = (b: DOMRect, k: number) => b.left + (b.width * k) / COLS;
/** Which tiles of it are in sight, row by row: all of the tile on the screen, with nothing else over it. */
const tilesInSight = (el: Element) => {
  const b = el.getBoundingClientRect();
  const v = screenNow();
  const card = el.closest(".pl-need-crop") ?? el.parentElement!;
  const [right, bottom] = [v.left + v.width, v.top + v.height];
  const shown = Array<boolean>(TILES).fill(false);
  for (let row = 0; row < BLOCK.rows; row++)
    for (let col = 0; col < BLOCK.cols; col++) {
      const [r0, c0] = [row * ROW_TILES, col * COL_TILES];
      const [x0, x1] = [Math.max(colAt(b, c0), v.left), Math.min(colAt(b, c0 + COL_TILES), right)];
      const [y0, y1] = [Math.max(rowAt(b, r0), v.top), Math.min(rowAt(b, r0 + ROW_TILES), bottom)];
      if (x1 <= x0 || y1 <= y0 || !card.contains(document.elementFromPoint((x0 + x1) / 2, (y0 + y1) / 2))) continue;
      // half a pixel of room: a frame at the very edge of the screen is all there
      for (let r = r0; r < r0 + ROW_TILES; r++)
        for (let c = c0; c < c0 + COL_TILES; c++)
          shown[r * COLS + c] = rowAt(b, r) >= v.top - 0.5 && rowAt(b, r + 1) <= bottom + 0.5 && colAt(b, c) >= v.left - 0.5 && colAt(b, c + 1) <= right + 0.5;
    }
  return shown;
};
const waited = (since: number) => performance.now() - since >= TOO_SOON_MS;

/** My guesses, one at a time: the picture, what I think it says, and one press for "Right". Each one has to be on the screen
 *  before it can be taken, one press takes one, and there is no way to take them all. */
export function Quick({ items, answers, crops, noPicture, onHear, onHush, onAnswer, onLive, onClose }: QuickProps) {
  // the round is fixed when it starts, so "3 of 80" never moves under the teacher
  const [round] = useState(() => items.filter((r) => !answers[r.id] && guessOf(r)).map((r) => r.id));
  const [at, setAt] = useState(0);
  const [typed, setTyped] = useState<string | null>(null); // null = not changing it
  const [drawn, setDrawn] = useState(""); // the piece whose picture is ready
  const [broken, setBroken] = useState(""); // the piece whose picture would not show
  const seen = useRef({ id: "", since: [] as number[], done: [] as boolean[] }); // per tile of the math: in sight since when, and long enough once
  const stuck = useRef({ id: "", top: 0 }); // a piece whose picture would not come all the way into sight, and where it stood then
  const asked = useRef(""); // the piece whose picture was brought back once, on a screen where it and the button do not show together
  const panel = useRef<HTMLDivElement>(null);
  const right = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const buttonsWere = useRef<number | null>(null);
  const waitsAt = useRef<number | null>(null); // where the page stood when a piece came up before its picture did

  const byId = new Map(items.map((r) => [r.id, r]));
  const r = byId.get(round[at]); // gone if a person put this math into words another way meanwhile
  const answer = r && answers[r.id];
  const words = r ? answer || guessOf(r) : "";
  const crop = r && crops[r.id];
  const canTake = !!r && !!words && drawn === r.id;
  const noShow = !!r && (broken === r.id || (!crop && noPicture.includes(r.id)));
  const noShowSay = r ? `I couldn't show this one. Look at page ${r.page} of your file, then answer it in the list.` : "";
  const changing = typed !== null;
  const mine = plain(typed ?? "");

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
    onHush(); // it was saying the piece that is going away
    if (k >= round.length) return onClose("end", took);
    buttonsWere.current = changing ? null : (right.current?.getBoundingClientRect().top ?? null);
    setTyped(null);
    setAt(k);
    onLive(`${did} ${wordsAt(k)}`);
  };

  /** The math the guess is about: the frame in the picture, or all of the picture when it has none. */
  const math = () => panel.current?.querySelector(".pl-need-frame") ?? panel.current?.querySelector("img");
  /** It is what the guess is checked against, so it has to be in sight, not only on the page. */
  const pictureInSight = () => {
    const el = math();
    return !!el && enoughShows(el, true);
  };
  const lookForPicture = () => {
    if (!r) return;
    // also while its picture is not ready: going on and right back must not carry the old look over
    if (seen.current.id !== r.id) seen.current = { id: r.id, since: Array(TILES).fill(0), done: Array(TILES).fill(false) };
    if (drawn !== r.id) return;
    const { since, done } = seen.current;
    const el = math();
    const shown = el ? tilesInSight(el) : [];
    for (let k = 0; k < TILES; k++) {
      if (!shown[k]) since[k] = 0; // a tile that only flew past was not seen
      else since[k] ||= performance.now();
      if (since[k] && waited(since[k])) done[k] = true;
    }
  };
  const allSeen = () => !!r && seen.current.id === r.id && seen.current.done.every(Boolean);
  /** On a very small screen the picture and the button never show together: there, having seen the picture is enough. */
  const bothFit = () => {
    const [pic, btn] = [".pl-need-crop", ".pl-btn"].map((q) => panel.current?.querySelector(q)?.getBoundingClientRect());
    return !!pic && !!btn && btn.bottom - pic.top <= screenNow().height - HEADER_PX - EDGE_PX;
  };
  /** All of the button, or with `part` a good part of it. */
  const buttonInSight = (part = false) => {
    const b = panel.current?.querySelector(".pl-btn")?.getBoundingClientRect();
    const v = screenNow();
    if (!b) return false;
    const high = Math.min(b.bottom, v.top + v.height) - Math.max(b.top, v.top);
    const wide = Math.min(b.right, v.left + v.width) - Math.max(b.left, v.left);
    return part ? high >= Math.min(b.height, v.height) / 2 && wide >= Math.min(b.width, v.width) / 4 : high >= b.height && wide >= b.width;
  };
  /** The picture as far in sight as it comes, and not moved since. */
  const cannotShowMore = () => !!r && stuck.current.id === r.id && Math.abs((math()?.getBoundingClientRect().top ?? 0) - screenNow().top - stuck.current.top) < EDGE_PX;
  /** Nobody can have checked my guess before its picture was in sight, or in the first moment after. */
  const looked = () => {
    if (!r || !canTake) {
      if (noShow) onLive(noShowSay);
      return false;
    }
    lookForPicture();
    const { since, done } = seen.current;
    // a button far off the screen can still be pressed with Enter, so on a small screen one of the two has to be in sight
    if (allSeen() && (pictureInSight() || (buttonInSight(true) && (!bothFit() || asked.current === r.id)) || cannotShowMore())) return true;
    if (!allSeen() && done.every((was, k) => was || since[k])) return false; // all in sight, but only just
    const again = allSeen(); // seen before, and out of sight at this press
    onHush(); // its bar may be what hides the picture
    showPanel();
    // the next press counts at any size. Where the picture and the button do show together, it has to be in sight at that press too.
    if (again) asked.current = pictureInSight() && buttonInSight() ? "" : r.id;
    showRest();
    lookForPicture();
    stuck.current = { id: pictureInSight() ? "" : r.id, top: (math()?.getBoundingClientRect().top ?? 0) - screenNow().top };
    onLive(LOOK_FIRST);
    return false;
  };
  /** Math bigger than the screen: on to the first part of it that was not in sight yet. */
  const showRest = () => {
    const el = math();
    const n = seen.current.done.indexOf(false);
    if (!el || n < 0) return;
    const b = el.getBoundingClientRect();
    const row = Math.floor(n / COLS);
    const v = screenNow();
    // from the row before it, so nothing between the two is skipped
    const top = rowAt(b, Math.max(row - 1, 0));
    if (v.width >= window.innerWidth - 1) {
      if (rowAt(b, row) < 0 || rowAt(b, row + 1) > window.innerHeight) window.scrollBy({ top: top - EDGE_PX, behavior: "instant" });
      return;
    }
    // zoomed in with two fingers: only bringing a thing into view moves the zoomed part, so a screenful of the math is marked for it
    const left = colAt(b, Math.max((n % COLS) - 1, 0));
    const spot = document.createElement("span");
    const from = el.parentElement!.getBoundingClientRect();
    spot.style.cssText = `position:absolute;left:${left - from.left}px;top:${top - from.top}px;width:${Math.min(b.right - left, v.width - 2 * EDGE_PX)}px;height:${Math.min(b.bottom - top, v.height - 2 * EDGE_PX)}px`;
    el.parentElement!.append(spot);
    spot.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
    spot.remove();
  };
  /** The card from its top, or, when a long guess would leave "Right" below a small screen, as far down as shows both. */
  const showPanel = () => {
    panel.current?.scrollIntoView({ block: "start", behavior: "instant" });
    const pic = panel.current?.querySelector(".pl-need-crop");
    const [box, btn] = [pic, right.current].map((el) => el?.getBoundingClientRect());
    if (box && btn && btn.bottom > window.innerHeight - EDGE_PX) window.scrollBy({ top: Math.min(btn.bottom - window.innerHeight + EDGE_PX, box.top - HEADER_PX), behavior: "instant" });
    const look = math() ?? pic;
    const b = look?.getBoundingClientRect();
    // all of the framed math, or its top when it is taller than the screen
    const edge = b ? Math.max(0, Math.min(EDGE_PX, (window.innerHeight - b.height) / 2)) : 0; // all of it, when it just fits
    if (b && (b.bottom > window.innerHeight - edge || b.top < edge)) window.scrollBy({ top: Math.min(b.bottom - window.innerHeight + edge, b.top - edge), behavior: "instant" });
    if (look && !enoughShows(look)) look.scrollIntoView({ block: "center", inline: "center", behavior: "instant" }); // a tiny screen, or zoomed in far
  };

  const takeIt = () => {
    if (!r || !looked()) return;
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
    // my own words, sent back as they were, are still my guess: the same rules as for "Right"
    const same = mine === plain(words);
    if (same && !looked()) return;
    if (same && answer) return go(1, "Kept.");
    onAnswer(r.id, mine, mine === plain(guessOf(r)));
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
    const el = panel.current?.querySelector(".pl-need-crop");
    const pic = el?.getBoundingClientRect();
    if (was === null || !el || !pic || pic.top < 0 || pic.top + pic.height / 2 < HEADER_PX || pic.bottom > window.innerHeight || !tilesInSight(math() ?? el).every(Boolean)) showPanel(); // unless the picture went out of sight
    waitsAt.current = math() ? null : window.scrollY;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [at, changing]);
  // a picture that came late is put in sight then, unless the page was scrolled meanwhile
  useLayoutEffect(() => {
    const el = math();
    if (waitsAt.current === null || !el || drawn !== r?.id) return;
    if (window.scrollY === waitsAt.current && !tilesInSight(el).every(Boolean)) showPanel();
    waitsAt.current = null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [drawn]);
  // the box grows with the words, so a long sentence is never cut off
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [typed]);
  // looked at on every frame until the picture has been in sight long enough: one look at a bad moment must not cost a press
  useEffect(() => {
    let frame = 0;
    const look = () => {
      lookForPicture();
      if (r && drawn === r.id && !allSeen()) frame = requestAnimationFrame(look);
    };
    look();
    return () => cancelAnimationFrame(frame);
  });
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
        {crop && r && !noShow ? (
          <Marks
            key={r.id}
            crop={crop}
            page={r.page}
            onDrawn={() => setDrawn(r.id)}
            onBroken={() => setBroken(r.id)}
          />
        ) : (
          <span>{noShow ? noShowSay : r ? `Getting the picture from page ${r.page}…` : "You put this one into words already."}</span>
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
              data-typed={mine && mine !== plain(words) ? true : undefined}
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
