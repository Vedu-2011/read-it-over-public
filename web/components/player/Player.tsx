"use client";
// /fix as a player for your worksheet: drop a page, it appears at once, each piece of math gets a flat outline when the
// engine finds it, then one play control reads the page and one switch flips Today / Fixed. The one thing that moves is
// the highlight on the word being read.
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { flushSync } from "react-dom";
import { EngineStopped, OLD_WORK, fixOpen, lookAt, openInEngine, phraseFor, type PhraseKind } from "@/lib/engine-client";
import { cropReadings, drawnThere, type Crop } from "@/lib/pdf";
import { hasNoPlace } from "@/lib/readings";
import { buildWebCopy } from "@/lib/webcopy";
import type { FractionStyle, Reading } from "@/lib/types";
import { takeEarlySample } from "@/lib/early";
import { isPdf, takeSample } from "@/lib/handoff";
import { TAGGED_SHORT } from "./copy";
import { Hero, type Opening } from "./Hero";
import { PageView, contentBox, type NowMark, type PageState } from "./PageView";
import { boxOf, inside } from "./pages";
import { Controls } from "./Controls";
import { Steps } from "./Steps";
import { Needs, openGuesses } from "./Needs";
import { QUICK_FROM } from "./Quick";
import { PageMap, PagesButton, pageInView, pageMarks } from "./PageMap";
import { Finish, savedSay, unreadSpots } from "./Finish";
import { AddMath } from "./AddMath";
import { AddedList } from "./Added";
import { asReading, cutText, forEngine, fromPdf, isAdded, nextId, notSure, NOT_WRITTEN, overDrawing, stoodInFor, whyNot, type Added, type Spot as AddSpot } from "./add";
import { MAX_BYTES, failedWords, fileProblem, pageLines, pictureWords, readyPages, type PageRead } from "./reading";
import { sameReadings, standing, type FullReport } from "./report";
import { inOrder, stillUnread, unreadNote } from "./unread";
import {
  cueTarget,
  firstInView,
  fixedWords,
  matchSpot,
  pickExample,
  wordRect,
  type Line,
  type Rect,
  type Mode,
  type Spot,
} from "./script";
import { partRect, step, type Key, type MathNode } from "./explore";
import { readFrom, sayOnce, type Cursor } from "./voice";
import { stillOpen, useEngineDoc } from "./useEngineDoc";
import "./player.css";
import "./add.css";

const EXPLORE_KEYS: Key[] = [
  "Enter",
  "Escape",
  "ArrowUp",
  "ArrowDown",
  "ArrowLeft",
  "ArrowRight",
  "Home",
  "End",
];
const FIX_DEBOUNCE_MS = 350;
const NO_READER_HERE = "I can't write a new fixed PDF without the reader. Load the page again to get it back. The web copy still works.";
const AROUND_PT = 64; // how much of the page a "Can't tell" card shows on each side: a blank or a word printed next to the math
const AROUND_PHONE_PT = 30; // less on a phone, so the math itself stays big
/** A long file takes a few seconds to write; past this I say it failed instead of leaving the button grey for good. */
const FIX_TIMEOUT_MS = 180_000;
/** A look under a box, or a shortcut's words: it waits behind a PDF that is being written. */
const LOOK_TIMEOUT_MS = 180_000;
const SCROLL_MARGIN_PX = 120;
const UNSURE_IN_VIEW = 0.65; // share of the screen a piece may sit down the page and still be seen without help (the phone has a bar below)
const ONE_AT_A_TIME = "I open one PDF at a time, so I opened the first. Drop the next one after.";
const LEAVE = "Your answers are not in a saved file yet. If you go on, they are gone.";
const LEAVE_SOME = "Some of your answers did not go into the PDF. Save the web copy to keep them. If you go on, they are gone.";
const MISS = "I can miss some. Please look before you hand this out.";
const NO_VOICE = "No voice on this device, so the words light up without sound.";

function baseName(name: string) {
  return name.replace(/\.pdf$/i, "") || "worksheet";
}

/** The saved file's name. A computer takes 255 bytes at most, and a browser cuts a longer one anywhere, ending and all. */
function saveName(name: string, end: string) {
  const letters = [...baseName(name)];
  while (new TextEncoder().encode(letters.join("")).length > 200) letters.pop();
  return letters.join("").trimEnd() + end;
}

function download(data: BlobPart, type: string, filename: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

type Played = Cursor & { mode: Mode };
/** What the teacher chose for a "Can't tell". My own guess, taken as it is, still follows the fraction setting. */
type Pick = { text: string; guess: boolean };
/** The teacher is pointing at math I missed. `edit` = a piece being changed; `from` = the button that opened this. */
/** `asked`: the spot I can't read that the box was put on. */
type Adding = { page: number; spot: AddSpot | null; edit: Added | null; lastId: string | null; from: string; asked: string | null };
const unreadKey = (page: number, spot: AddSpot) => `${page}:${spot.join()}`;
/** One step back: the added pieces as they were, and what the button says. */
type Undo = { added: Added[]; words: string };
const NO_ADDED: Added[] = [];
const WIDE_PX = 1024;

const NO_READINGS: Reading[] = [];
const NO_DRAWINGS: PageRead["facts"]["drawings"] = [];
const NO_UNREAD: PageRead["facts"]["unread"] = [];

/** The same function for the whole life of the player, always running the newest version, so 60 pages don't redraw. */
function useStable<A extends unknown[]>(fn: (...args: A) => void): (...args: A) => void {
  const latest = useRef(fn);
  useLayoutEffect(() => {
    latest.current = fn;
  });
  return useCallback((...args: A) => latest.current(...args), []);
}

function stateOf(p: PageRead | null | undefined): PageState {
  if (!p) return "waiting";
  if (p.failed) return "failed";
  if (p.facts.picture) return "picture";
  return p.facts.blank ? "blank" : "read";
}

/** Gliding down, the site header slides away: a page lands this close to the top, so the end of the page before it is
 *  out of view (the gap between pages is wider than this). */
const LAND_MARGIN_PX = 20;
/** A move smaller than this is no move. */
const STILL_PX = 8;
/** Room kept around the phone bar at the bottom of the screen. */
const DOCK_ROOM_PX = 20;
/** The floating phone bar is gone this far before the finish headline or its numbers reach it, so a fast scroll never catches it on them. */
const DOCK_LEAD_PX = 160;

function scrollToEl(el: HTMLElement, reduced: boolean, margin?: number) {
  const at = window.scrollY + el.getBoundingClientRect().top;
  const down = at - LAND_MARGIN_PX > window.scrollY;
  const top = at - (margin ?? (down ? LAND_MARGIN_PX : SCROLL_MARGIN_PX));
  window.scrollTo({ top, behavior: reduced ? "auto" : "smooth" });
}

const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
/** These move the page. Space does too, unless it presses something. */
const SCROLL_KEYS = ["PageUp", "PageDown", "Home", "End", "ArrowUp", "ArrowDown", " "];
const TAKES_KEYS = "button, a, input, select, textarea, summary, [role]";

/** The reader's three start-up steps (public/engine-worker.js), in plain words. */
const BOOT_WORDS: Record<number, string> = {
  1: "fetching its code, the slow part",
  2: "setting up the PDF tools",
  3: "loading the math reader",
};

/** Past this the page has been scrolled by someone, so I leave it where they put it. */
const SCROLLED_PX = 40;
/** How long the page takes to glide to the first math, with room to spare: a Play pressed on the way starts there too. */
const LANDING_MS = 1200;

/** Asks the reader about the file that is open in it, opening the file again if the reader had to restart. */
async function withOpen<T>(doc: { id: number; bytes: Uint8Array; name: string }, skip: number[], ask: () => Promise<T>): Promise<T> {
  try {
    return await ask();
  } catch (err) {
    if (err instanceof EngineStopped || !/no longer open/.test(String(err)) || !stillOpen(doc.id)) throw err;
    await openInEngine(doc.id, doc.bytes, doc.name, skip);
    return ask();
  }
}

/** Worksheets are mostly set in Helvetica or Arial, so measuring in it puts the lit word on the printed word. */
let measureCtx: CanvasRenderingContext2D | null | undefined;
function measureText(s: string): number {
  if (measureCtx === undefined) {
    measureCtx = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
    if (measureCtx) measureCtx.font = "100px Helvetica, Arial, sans-serif";
  }
  return measureCtx ? measureCtx.measureText(s).width : s.length;
}

/** Where an element sits in the window once every move is over: the page may still be gliding in when the voice starts. */
function restingTop(el: HTMLElement): number {
  let top = -window.scrollY;
  for (let e: HTMLElement | null = el; e; e = e.offsetParent as HTMLElement | null) top += e.offsetTop;
  return top;
}

/** From the first line with math to the last one. */
function mathLines(lines: Line[]): Line[] {
  const math = lines.flatMap((l, i) => (l.pieces.some((p) => p.mathId) ? i : []));
  return math.length ? lines.slice(math[0], math[math.length - 1] + 1) : lines;
}

/** The fixer and its file picker. The picker lives out here, in every state of the page: a file chosen while the sample
 *  opens behind the file window still arrives. */
export function Player() {
  const input = useRef<HTMLInputElement>(null);
  const takeRef = useRef<(file: File) => void>(() => {});
  const choose = useCallback(() => input.current?.click(), []);
  // a file picked while the page's code was still loading
  useEffect(() => {
    const el = input.current;
    const early = el?.files?.[0];
    if (!el || !early) return;
    el.value = "";
    takeRef.current(early);
  }, []);
  return (
    <>
      <Fixer takeRef={takeRef} onChoose={choose} />
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        data-testid="file-input"
        onChange={(ev) => {
          const f = ev.target.files?.[0];
          if (f) takeRef.current(f);
          ev.target.value = "";
        }}
      />
    </>
  );
}

interface FixerProps {
  /** where the file picker leaves a chosen file */
  takeRef: React.RefObject<(file: File) => void>;
  onChoose: () => void;
}

/** The phone bar rests at the end of the pages, above the finish, so it never lies on the headline or its numbers.
 *  While the voice goes on and that place has scrolled out at the top, the bar floats at the bottom of the screen, so
 *  Pause stays in reach; it lets the headline and its numbers go by first. */
function useDockFloats(slot: React.RefObject<HTMLDivElement | null>, on: boolean): boolean {
  const [floats, setFloats] = useState(false);
  useEffect(() => {
    if (!on) return;
    const look = () => {
      const bar = slot.current?.firstElementChild;
      if (!slot.current || !bar) return;
      const rest = slot.current.getBoundingClientRect();
      const top = window.innerHeight - bar.getBoundingClientRect().height - DOCK_ROOM_PX;
      const said = document.querySelector(".pl-band-top")?.getBoundingClientRect();
      setFloats(rest.top < 0 && !(said && said.bottom > top - DOCK_LEAD_PX && said.top < window.innerHeight + DOCK_LEAD_PX));
    };
    look();
    window.addEventListener("scroll", look, { passive: true });
    window.addEventListener("resize", look);
    return () => {
      window.removeEventListener("scroll", look);
      window.removeEventListener("resize", look);
      setFloats(false);
    };
  }, [slot, on]);
  return floats;
}

function Fixer({ takeRef, onChoose }: FixerProps) {
  const e = useEngineDoc();
  const { doc, pages, engine } = e;
  const [style, setStyle] = useState<FractionStyle>("teacher");
  const [mode, setMode] = useState<Mode>("fixed");
  const [moreEl, setMoreEl] = useState<HTMLDivElement | null>(null);
  const [finishInView, setFinishInView] = useState(false);
  useEffect(() => {
    if (!moreEl) return;
    const io = new IntersectionObserver(([e]) => setFinishInView(e.isIntersecting), { rootMargin: "0px 0px -45% 0px" });
    io.observe(moreEl);
    return () => io.disconnect();
  }, [moreEl]);
  const dockSlot = useRef<HTMLDivElement>(null);
  const [picks, setPicks] = useState<Record<string, Pick>>({});
  const [added, setAdded] = useState<Added[]>(NO_ADDED);
  const [undo, setUndo] = useState<Undo | null>(null);
  const [adding, setAdding] = useState<Adding | null>(null);
  const [passed, setPassed] = useState<string[]>([]); // spots I can't read that the teacher looked at and left, oldest first
  const [playing, setPlaying] = useState(false);
  const following = useRef(true); // the page scrolls along with the voice
  const moved = useRef(false); // the page has been scrolled since this file opened
  const landing = useRef({ page: 0, until: 0 }); // the glide to the first math
  const landedOn = useRef(0); // the file that has had its glide, so it never happens twice
  const [cursor, setCursor] = useState<Played | null>(null);
  const [pressed, setPressed] = useState<{
    id: string;
    page: number;
    words: string;
    unsure: boolean;
    mode: Mode;
  } | null>(null);
  const [explore, setExplore] = useState<{
    id: string;
    path: number[];
    say: string;
  } | null>(null);
  const [touched, setTouched] = useState(false);
  const [live, setLive] = useState("");
  const [noVoice, setNoVoice] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [fixed, setFixed] = useState<{
    key: string;
    bytes: Uint8Array;
    report: FullReport;
  } | null>(null);
  const [fixError, setFixError] = useState<string | null>(null);
  const [fixing, setFixing] = useState(false);
  const [failedKey, setFailedKey] = useState("");
  const [opening, setOpening] = useState<Opening>(null);
  const [several, setSeveral] = useState(false); // files came in together, and I took the first PDF
  const [saved, setSaved] = useState<{ key: string; say: string } | null>(null);
  const [kept, setKept] = useState(""); // the answers as they were when a file with every one of them was saved
  const [quick, setQuick] = useState(false); // my guesses are being gone through one at a time
  const [saveFirst, setSaveFirst] = useState(false); // my guesses were asked for over half-typed words
  const [quickRun, setQuickRun] = useState(0);
  const [quickNote, setQuickNote] = useState(""); // the result line as it was when that started
  const [noPicture, setNoPicture] = useState<string[]>([]); // pieces whose picture could not be cut out
  const unsaved = useRef(""); // what to ask before leaving, while there are answers that are in no saved file
  const [cropState, setCropState] = useState<{
    doc: number;
    crops: Record<string, Crop>;
  }>({ doc: 0, crops: {} });
  const [reduced] = useState(
    () => typeof window !== "undefined" && prefersReducedMotion(),
  );
  const stopVoice = useRef<(() => void) | null>(null);
  const [heard, setHeard] = useState(false); // this file has been played: its math goes on wearing its words
  const ended = useRef(false); // the voice came to the end by itself, nobody paused it
  const playSoon = useRef(false); // the sample was asked for: it plays as soon as it is open
  const headline = useRef<HTMLHeadingElement>(null);
  const problemRef = useRef<HTMLDivElement>(null);

  useEffect(() => () => stopVoice.current?.(), []);

  // ---- the two scripts ----
  const all = useMemo(() => pages.flatMap((p) => p?.readings ?? NO_READINGS), [pages]);
  const answers = useMemo(() => {
    const guesses = new Map(all.map((r) => [r.id, r.speech]));
    return Object.fromEntries(Object.entries(picks).map(([id, p]) => [id, (p.guess && guesses.get(id)) || p.text]));
  }, [picks, all]);
  // the pages as they are shown and heard: what I read, with the math added by hand in its place
  const shownPages = useMemo(() => {
    if (!added.length) return pages;
    return pages.map((p, i) => {
      const mine = added.filter((a) => a.page === i + 1);
      if (!p || !mine.length) return p;
      const stoodIn = stoodInFor(mine, p.readings);
      return {
        ...p,
        readings: [...p.readings.filter((r) => r.status === "ok" || answers[r.id] || !stoodIn.has(r.id)), ...mine.map(asReading)],
        facts: { ...p.facts, drawings: p.facts.drawings.filter((d) => !mine.some((a) => overDrawing(a, d.bbox))), unread: stillUnread(p.facts.unread, mine) },
      };
    });
  }, [pages, added, answers]);
  const shown = useMemo(() => shownPages.flatMap((p) => p?.readings ?? NO_READINGS), [shownPages]);
  const texts = useMemo(() => (doc ? doc.texts.map((t) => cutText(t, added)) : []), [doc, added]);
  const count = doc?.count ?? 0;
  const firstMath = all[0]?.page ?? 0;
  const ready = doc ? readyPages(pages, doc.texts) : 0;
  const [today, fixedLines] = useMemo(() => {
    const lines = (m: Mode) => (doc ? doc.infos.slice(0, ready).flatMap((info, i) => pageLines(m, info, texts[i], shownPages[i]!, answers)) : []);
    // the New York page is here for Question 16: its lines with math, not the page number and "GO ON" under them
    return doc?.sample ? [mathLines(lines("today")), mathLines(lines("fixed"))] : [lines("today"), lines("fixed")];
  }, [doc, texts, shownPages, ready, answers]);
  // the voice reads from here, so pages that are read while it plays join the end of the line
  const lines = useRef<{ today: Line[]; fixed: Line[]; done: boolean }>({
    today: [],
    fixed: [],
    done: false,
  });
  useLayoutEffect(() => {
    lines.current = { today, fixed: fixedLines, done: ready >= count };
  }, [today, fixedLines, ready, count]);
  const byMode = useMemo(
    () => ({ today, fixed: fixedLines }),
    [today, fixedLines],
  );

  const stop = useCallback(() => {
    ended.current = false;
    stopVoice.current?.();
    stopVoice.current = null;
    setPlaying(false);
  }, []);
  /** Stops the voice and the glide to its next word too, for a guess that has to stay in sight. */
  const hush = useCallback(() => {
    stop();
    window.scrollTo({ top: window.scrollY, behavior: "instant" });
  }, [stop]);

  const onSilent = useCallback(() => setNoVoice(true), []);

  const playFrom = useCallback((m: Mode, spot: Spot) => {
    stopVoice.current?.();
    setPressed(null);
    setExplore(null);
    setTouched(true);
    setHeard(true);
    setPlaying(true);
    ended.current = false;
    setNoVoice(false); // said again if there is still no voice this time
    stopVoice.current = readFrom({ at: (i) => lines.current[m][i], done: () => lines.current.done }, spot, {
      onWord: (c) => setCursor({ ...c, mode: m }),
      onWait: () => setLive("Reading the next page. The voice goes on when it is ready."),
      onSilent: () => {
        setNoVoice(true);
        setLive(NO_VOICE);
      },
      onEnd: () => {
        stopVoice.current = null;
        ended.current = true;
        setPlaying(false);
        setCursor(null);
      },
    });
  }, []);

  const onPlay = useCallback(() => {
    if (playing) return stop();
    following.current = true;
    const startAt = () => {
      if (count < 2) return 0;
      // start with the page on the screen, or the last one that is ready before it. Nobody has scrolled yet = the first math,
      // not the cover.
      const gliding = performance.now() < landing.current.until ? landing.current.page : 0;
      const at = Math.min(gliding || (moved.current ? 0 : firstMath) || pageInView(), ready);
      const script = lines.current[mode];
      const first = Math.max(0, script.findIndex((l) => l.page >= at));
      const n = (script[first]?.page ?? 1) - 1;
      const [info, page] = [doc?.infos[n], pages[n]];
      const crop = info && page ? contentBox(info, doc!.texts[n].items, page.readings, [...page.facts.drawings, ...page.facts.unread]) : null;
      return info && crop ? firstInView(script, first, (r) => inside(boxOf(info, r), crop)) : first;
    };
    const spot =
      cursor && cursor.mode === mode
        ? cursor
        : cursor
          ? matchSpot(lines.current[cursor.mode], cursor, lines.current[mode])
          : { line: startAt(), piece: 0 };
    playFrom(mode, spot);
  }, [playing, stop, cursor, mode, playFrom, count, ready, firstMath, doc, pages]);

  // the demo: flip mid-play and carry on from the same place on the page
  const onMode = useCallback(
    (m: Mode) => {
      if (m === mode) return;
      setMode(m);
      setLive(
        m === "today"
          ? "Today: what the file says now."
          : "Fixed: the fixed reading.",
      );
      const start = { line: 0, piece: 0 };
      // the New York page has read its question to the end: the other side of the switch reads it too
      if (!cursor) return void (doc?.sample && ended.current && playFrom(m, start));
      // on the New York page the switch compares the question itself: past its first line, it starts there again
      const spot = doc?.sample && cursor.line > 0 ? start : matchSpot(lines.current[cursor.mode], cursor, lines.current[m]);
      if (playing) playFrom(m, spot);
      else setCursor(null);
    },
    [mode, cursor, playing, playFrom, doc],
  );

  // ---- what is lit on the page ----
  const now: (NowMark & { page: number }) | null = useMemo(() => {
    if (cursor) {
      const line = byMode[cursor.mode][cursor.line];
      const piece = line?.pieces[cursor.piece];
      if (!piece) return null;
      if (line.note) return { page: piece.page, rect: piece.rect, note: true, mode: cursor.mode };
      if (piece.mathId)
        return {
          page: piece.page,
          rect: piece.rect,
          mathId: piece.mathId,
          words: piece.text,
          unsure: piece.unsure,
          mode: cursor.mode,
        };
      return {
        page: piece.page,
        rect: wordRect(piece, cursor.from, cursor.to, measureText),
        mode: cursor.mode,
      };
    }
    if (pressed) {
      const r = shown.find((x) => x.id === pressed.id);
      if (r)
        return {
          page: r.page,
          rect: r.bbox,
          mathId: r.id,
          words: pressed.words,
          unsure: pressed.unsure,
          mode: pressed.mode,
        };
    }
    return null;
  }, [cursor, pressed, shown, byMode]);

  const caption = useMemo(() => {
    // one piece pressed on the page: its words are here in full, for when the paper has no clear room for them
    if (!cursor && pressed) return pressed.mode !== mode ? null : { before: "", word: pressed.words, after: "", unsure: pressed.unsure };
    if (!cursor) return null;
    const line = byMode[cursor.mode][cursor.line];
    const piece = line?.pieces[cursor.piece];
    if (!line || !piece) return null;
    const a = piece.start + cursor.from;
    const b = piece.start + cursor.to;
    return {
      before: line.text.slice(0, a),
      word: line.text.slice(a, b),
      after: line.text.slice(b),
      note: line.note,
      unsure: piece.unsure,
    };
  }, [cursor, pressed, mode, byMode]);

  // The page follows the voice until the person scrolls or goes somewhere else. From then on it is theirs: it follows
  // again only when they press Play, so nobody is ever pulled back.
  useEffect(() => {
    const leave = () => {
      following.current = false;
      landing.current.until = 0; // the glide to the first math ends here too
    };
    const own = () => {
      leave();
      moved.current = true;
    };
    const key = (ev: KeyboardEvent) => {
      const el = ev.target as Element;
      if (!ev.defaultPrevented && SCROLL_KEYS.includes(ev.key) && (ev.key !== " " || !el.closest?.(TAKES_KEYS))) own();
    };
    const bar = (ev: PointerEvent) => ev.target === document.documentElement && own(); // the scroll bar
    const focus = (ev: FocusEvent) => !(ev.target as Element).closest?.('[role="radiogroup"], [data-testid^="play"]') && leave();
    window.addEventListener("wheel", own, { passive: true });
    window.addEventListener("touchmove", own, { passive: true });
    window.addEventListener("keydown", key);
    window.addEventListener("pointerdown", bar);
    window.addEventListener("focusin", focus);
    return () => {
      window.removeEventListener("wheel", own);
      window.removeEventListener("touchmove", own);
      window.removeEventListener("keydown", key);
      window.removeEventListener("pointerdown", bar);
      window.removeEventListener("focusin", focus);
    };
  }, []);

  // keep the lit word in view
  useEffect(() => {
    if (!now || !cursor) return; // a press is already where the person is looking
    if (!stopVoice.current) return; // the voice was stopped after this word: the page stays where it is
    const el = document.querySelector<HTMLElement>(
      `.pl-leaf[data-leaf="${now.page}"] ${now.note ? ".pl-picture" : now.mathId ? `[data-box="${now.mathId}"]` : ".pl-now"}`,
    );
    if (!el) return;
    const r = el.getBoundingClientRect();
    const dock = window.innerWidth < 1024 ? 150 : 0;
    if (
      r.top > SCROLL_MARGIN_PX &&
      r.bottom < window.innerHeight - SCROLL_MARGIN_PX - dock
    ) {
      return;
    }
    if (!following.current) return;
    // a footer in the margin I cut away ("GO ON", "Page 8"): there is nothing to see there, so the page stays with the math
    const paper = el.closest<HTMLElement>(".pl-page[data-cropped]")?.getBoundingClientRect();
    if (paper && (r.top >= paper.bottom || r.bottom <= paper.top)) return;
    const lift = window.innerHeight * 0.38;
    // near the top of its page: land the page at the top, so the end of the page before is out of sight
    const leafEl = el.closest<HTMLElement>(".pl-leaf");
    const leaf = leafEl?.getBoundingClientRect();
    // a page that fits above the bar lands whole, and then stays put for every word on it
    const whole = !!leaf && leaf.height <= window.innerHeight - dock - LAND_MARGIN_PX;
    const atPage = leaf && (whole || r.top - leaf.top < lift) ? restingTop(leafEl!) : null;
    // going up the header comes back, so the page keeps room under it
    const move = atPage === null ? r.top - lift : atPage - (atPage < 0 ? SCROLL_MARGIN_PX : LAND_MARGIN_PX);
    if (Math.abs(move) < STILL_PX) return; // already landed there: a glide to the same spot on every word would fight a scroll
    window.scrollTo({ top: window.scrollY + move, behavior: reduced ? "auto" : "smooth" });
  }, [now, cursor, reduced]);

  // ---- open a file ----
  const ticket = useRef(0); // the newest file asked for wins, even when an older one is slower to come off the disk
  useEffect(() => () => void ticket.current++, []); // left /fix while the file was still coming off the disk: let it go
  const clean = useCallback(() => {
    ticket.current++;
    playSoon.current = false;
    following.current = true;
    setOpening(null);
    setSeveral(false);
    stop();
    setCursor(null);
    setPressed(null);
    setExplore(null);
    setPicks({});
    setAdded(NO_ADDED);
    setUndo(null);
    setAdding(null);
    setQuick(false);
    setPassed([]);
    setFixed(null);
    setFixError(null);
    setFailedKey("");
    setTouched(false);
    setHeard(false);
  }, [stop]);

  const startFile = useCallback(
    async (file: File, more = false) => {
      if (unsaved.current && !window.confirm(unsaved.current)) return;
      clean();
      setSeveral(more);
      setOpening("file");
      e.newer();
      const mine = ticket.current;
      setLive(`Opening ${file.name}.`);
      const tooBig = file.size > MAX_BYTES ? fileProblem(new Uint8Array(), file.size) : null;
      if (tooBig) {
        setOpening(null);
        return e.fail(tooBig);
      }
      let bytes: Uint8Array;
      try {
        bytes = new Uint8Array(await file.arrayBuffer());
      } catch (err) {
        if (mine !== ticket.current) return;
        setOpening(null);
        console.error("Could not read the dropped file", err); // a folder, or a file that moved
        return e.fail({ message: "I couldn't open that.", hint: "Drop one PDF file, not a folder.", offerSample: true });
      }
      if (mine !== ticket.current) return;
      await e.open(file.name, bytes);
      if (mine === ticket.current) setOpening(null);
    },
    [e, clean],
  );

  useLayoutEffect(() => {
    takeRef.current = (file) => void startFile(file);
  }, [takeRef, startFile]);

  const startSample = useCallback(async () => {
    takeEarlySample(); // this press is the one that counts
    if (unsaved.current && !window.confirm(unsaved.current)) return;
    clean();
    const mine = ticket.current;
    setOpening("sample");
    setMode("fixed");
    playSoon.current = true;
    setLive("Opening the New York page.");
    await e.openSample();
    if (mine === ticket.current) setOpening(null);
  }, [e, clean]);

  // the sample was asked for before this page was here: on the home page, or by a press while its code was still loading
  const openWanted = useStable(() => {
    const early = takeEarlySample();
    const linked = window.location.hash === "#sample";
    if (linked) window.history.replaceState(window.history.state, "", window.location.pathname); // a reload starts empty
    if (!takeSample() && !early && !linked) return;
    void startSample();
    // nobody has pressed anything in this window yet, so the browser would keep the voice quiet: it waits for Play
    if (navigator.userActivation?.hasBeenActive === false) playSoon.current = false;
  });
  useEffect(() => openWanted(), [openWanted]);

  // the whole screen takes a drop, at any time
  useEffect(() => {
    let depth = 0;
    const hasFile = (ev: DragEvent) =>
      !!ev.dataTransfer && [...ev.dataTransfer.types].includes("Files");
    const enter = (ev: DragEvent) => {
      if (!hasFile(ev)) return;
      depth++;
      e.warm();
      setDragging(true);
    };
    const over = (ev: DragEvent) => {
      if (hasFile(ev)) ev.preventDefault();
    };
    const leave = () => {
      depth = Math.max(0, depth - 1);
      if (!depth) setDragging(false);
    };
    const drop = (ev: DragEvent) => {
      if (!hasFile(ev)) return;
      ev.preventDefault();
      depth = 0;
      setDragging(false);
      const files = [...(ev.dataTransfer?.files ?? [])];
      const f = files.find(isPdf) ?? files[0];
      if (f) void startFile(f, files.length > 1);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, [e, startFile]);

  const docKey = doc?.id ?? 0;
  // The old file can still be used while the new one opens. Nothing done to it may reach the new one: math is numbered
  // page by page, so the first piece in both files has the same id.
  const [shownDoc, setShownDoc] = useState(docKey);
  if (shownDoc !== docKey) {
    setShownDoc(docKey);
    setPlaying(false);
    setCursor(null);
    setPressed(null);
    setExplore(null);
    setPicks({});
    setAdded(NO_ADDED);
    setUndo(null);
    setAdding(null);
    setQuick(false);
    setNoPicture([]);
    setPassed([]);
    setFixed(null);
    setFixError(null);
    setFailedKey("");
    setTouched(false);
    setHeard(false);
    if (docKey) setLive(several ? ONE_AT_A_TIME : ""); // no file = the page just said why, so that stays
  }
  useLayoutEffect(() => {
    stopVoice.current?.();
    stopVoice.current = null;
    if (!docKey) return;
    headline.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    moved.current = false;
    landing.current = { page: 0, until: 0 };
  }, [docKey]);

  // The sample was asked for, so it plays without a second press. Runs after the page above is in place and its lines are known.
  useEffect(() => {
    if (!playSoon.current || !doc?.sample || !fixedLines.length) return;
    playSoon.current = false;
    following.current = true;
    playFrom("fixed", { line: 0, piece: 0 });
  }, [doc, fixedLines, playFrom]);

  // A state test opens on its cover. Once every page is read, the first page with math comes into view by itself, unless
  // the person has already scrolled, pressed play or picked something on a page.
  useEffect(() => {
    const onScroll = () => {
      if (window.scrollY > SCROLLED_PX) moved.current = true;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const onJump = useRef(false);
  const allRead = !!docKey && engine === "ready" && ready >= count;
  useEffect(() => {
    if (!allRead || landedOn.current === docKey) return;
    landedOn.current = docKey;
    // the "first math" button goes away now; a keyboard that was on it goes on from the headline
    if (onJump.current && document.activeElement === document.body) headline.current?.focus({ preventScroll: true });
    onJump.current = false;
    const el = document.getElementById(`pl-page-${firstMath}`);
    const busy = moved.current || window.scrollY > SCROLLED_PX || touched || !!document.activeElement?.closest(".pl-pages, .pl-more");
    if (firstMath < 2 || !el || busy) return;
    landing.current = { page: firstMath, until: reduced ? 0 : performance.now() + LANDING_MS }; // no glide = already there
    scrollToEl(el, reduced);
  }, [allRead, docKey, firstMath, touched, reduced]);

  useEffect(() => {
    if (!e.problem) return;
    stopVoice.current?.();
    problemRef.current?.focus();
  }, [e.problem]);

  // "Try another worksheet" takes its own button away with it: the keyboard goes on from the drop tile
  const toTile = useRef(false);
  useEffect(() => {
    if (doc || e.problem || !toTile.current) return;
    toTile.current = false;
    document.querySelector<HTMLElement>('[data-testid="choose"]')?.focus();
  }, [doc, e.problem]);

  // ---- status ----
  const unsure = useMemo(() => {
    const stoodIn = stoodInFor(added, all);
    return all.filter((r) => r.status !== "ok" && (answers[r.id] || !stoodIn.has(r.id)));
  }, [all, added, answers]);
  const many = count > 1;
  const reading = !!doc && ready < count;
  const working = !!doc && ready === 0;
  const fixKey = `${docKey}|${style}|${JSON.stringify(answers)}|${all.map((r) => r.id).join(",")}|${JSON.stringify(added.map(forEngine))}`;
  const workKey = `${docKey}|${JSON.stringify(picks)}|${JSON.stringify(added.map(forEngine))}`; // what a person put in, however fractions are said
  // The New York page's fixed PDF comes ready made. It is the right one only for the readings it was made from: the first
  // fraction setting, nothing answered, nothing added. Anything else, or a live reader that read something else, writes a new one.
  const { ahead } = e;
  const madeAhead = !!ahead && ahead.doc === docKey && style === "teacher" && !Object.keys(answers).length && !added.length && sameReadings(ahead.readings, all);
  const pdfNow = useMemo(
    () => (fixed?.key === fixKey ? fixed : madeAhead && ahead ? { key: fixKey, bytes: ahead.bytes, report: ahead.report } : null), // an older one holds older answers
    [fixed, fixKey, madeAhead, ahead],
  );
  const noReader = engine === "failed" && !pdfNow; // nothing here can write a PDF, so never "ready soon"
  const report = pdfNow?.report ?? null;
  const stands = useMemo(() => standing(pages.map((p, i) => p && { ...p, facts: shownPages[i]!.facts }), answers, report, added), [pages, shownPages, answers, report, added]);
  const left = stands.left;
  const blind = unreadSpots(stands);
  const canAdd = pages.some((p) => p && !p.facts.blank);
  const pieces = (n: number) => `${n} ${n === 1 ? "piece" : "pieces"} of math`;
  const title = !doc
    ? ""
    : working || (reading && !all.length)
      ? many
        ? "Reading your worksheet…"
        : "Reading your page…"
      : !all.length
        ? blind
          ? "I didn't find any math I can read."
          : "I didn't find any math here."
        : reading
          ? `I found ${pieces(all.length)} so far.`
          : blind && !left
            ? `I could read ${pieces(all.length)}.` // "found" would sound as if that were all of it
            : `I found ${pieces(all.length)}.`;
  const missed = `${MISS}${canAdd ? " If you see math, press Add math it missed." : ""}`;
  // a long file says this with its buttons and its map; one page has neither
  // on a slow line the reader takes a minute to come down: a number that moves says it is not stuck
  const percent = engine === "loading" && e.progress?.percent !== undefined && e.progress.step < 3 ? `, ${e.progress.percent}%` : "";
  const sub = many && !reading && all.length ? (stands.allTagged ? TAGGED_SHORT : "") : working
    ? e.progress && engine === "loading"
      ? `Setting up the reader in this browser: ${BOOT_WORDS[e.progress.step] ?? e.progress.label.toLowerCase()}${percent}.`
      : "Getting the reader ready."
    : reading
      ? "You can press play now. I'll keep reading the rest."
      : left
        ? `${left} ${left === 1 ? "needs" : "need"} you before the ${stands.read > 0 && stands.inPdf === 0 ? "file" : "PDF"} is done.`
        : all.length
          ? "Press play, then flip the switch while it reads."
          : missed;

  // said twice at most: when the first page can be heard, and when the whole file is read
  const resultNote = !doc || working ? "" : reading ? "The first page is ready to hear." : [title, !all.length && missed, firstMath > 1 && `The first is on page ${firstMath}.`, left > 0 && `${left} ${left === 1 ? "needs" : "need"} your choice.`, blind > 0 && unreadNote(stands.unread)].filter(Boolean).join(" ");

  // pictures of the "Can't tell" marks for their cards, cut as each page comes in
  const unsureKey = unsure.map((r) => r.id).join(",");
  const cropped = useRef<{ doc: number; ids: Set<string> }>({ doc: 0, ids: new Set() });
  useEffect(() => {
    if (!doc || !unsureKey) return;
    if (cropped.current.doc !== doc.id) cropped.current = { doc: doc.id, ids: new Set() };
    const mine = cropped.current;
    const missing = unsure.filter((r) => !mine.ids.has(r.id));
    if (!missing.length) return;
    missing.forEach((r) => mine.ids.add(r.id));
    const lost = new Set(pages.flatMap((p) => p?.facts.lost ?? []));
    cropReadings(doc.pdf, missing.filter((r) => !lost.has(r.id)), window.matchMedia("(max-width: 699px)").matches ? AROUND_PHONE_PT : AROUND_PT)
      .then((c) => {
        if (cropped.current !== mine) return;
        setCropState((old) => ({ doc: mine.doc, crops: old.doc === mine.doc ? { ...old.crops, ...c } : c }));
        setNoPicture((old) => [...old.filter((id) => !c[id]), ...missing.flatMap((r) => (c[r.id] ? [] : [r.id]))]);
      })
      .catch((err) => {
        if (cropped.current !== mine) return;
        missing.forEach((r) => mine.ids.delete(r.id));
        setNoPicture((old) => [...new Set([...old, ...missing.map((r) => r.id)])]);
        console.error("Could not cut out the marks", err);
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [docKey, unsureKey]);
  const crops = doc && cropState.doc === doc.id ? cropState.crops : {};

  const keyNow = useRef(fixKey);
  useEffect(() => {
    keyNow.current = fixKey;
  }, [fixKey]);
  // ---- the fixed PDF is written as soon as every page is read, and again after each answer; never two at once ----
  useEffect(() => {
    if (!doc || e.coming || engine !== "ready" || fixing || pdfNow || failedKey === fixKey) return;
    const t = setTimeout(() => {
      const skip = pages.flatMap((p, i) => (p?.failed ? [i + 1] : []));
      setFixing(true);
      withOpen(doc, skip, () => fixOpen(doc.id, all, answers, skip, FIX_TIMEOUT_MS, added.map(forEngine)))
        .then((res) => {
          setFixed({ key: fixKey, bytes: res.bytes, report: res.report as FullReport });
          setFixError(null);
        })
        .catch((err) => {
          console.error("Could not write the fixed PDF", err);
          if (keyNow.current !== fixKey || String(err).includes(OLD_WORK)) return; // the words changed meanwhile: this one was dropped, it did not fail
          setFailedKey(fixKey);
          setFixError("I couldn't write the fixed PDF. Your original file is unchanged. The web copy still works.");
        })
        .finally(() => setFixing(false));
    }, FIX_DEBOUNCE_MS);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [docKey, e.coming, engine, fixing, pdfNow, failedKey, fixKey]);

  const onPdf = useCallback(() => {
    if (!doc || !pdfNow) return;
    download(
      pdfNow.bytes as BlobPart,
      "application/pdf",
      saveName(doc.name, " - read it over.pdf"),
    );
    setSaved({ key: pdfNow.key, say: savedSay("pdf", stands) });
    // an answer the PDF could not take is still only on this page, so it counts as kept only once the web copy is saved
    const wrote = new Set([...(pdfNow.report.formulas_written ?? []), ...(pdfNow.report.added_written ?? [])]);
    if ([...Object.keys(picks), ...added.map((a) => a.id)].every((id) => wrote.has(id))) setKept(workKey);
    const n = (pdfNow.report.formulas_written?.length ?? 0) + (pdfNow.report.added_written?.length ?? 0);
    setLive(n ? `Fixed PDF saved: ${n} math ${n === 1 ? "piece" : "pieces"} tagged. Check your downloads.` : savedSay("pdf", stands));
  }, [doc, pdfNow, workKey, picks, added, stands]);

  const onWeb = useCallback(() => {
    if (!doc) return;
    const notes: Record<number, string> = {};
    pages.forEach((p, i) => {
      if (p?.failed) notes[i + 1] = `${failedWords(i + 1)} Check it by hand.`;
      else if (p?.facts.picture) notes[i + 1] = `${pictureWords(i + 1)} Check it by hand.`;
    });
    const html = buildWebCopy(baseName(doc.name), texts, shown, answers, notes);
    download(html, "text/html", saveName(doc.name, " - web copy.html"));
    setSaved({ key: fixKey, say: savedSay("web", stands) });
    setKept(workKey);
    setLive("Web copy saved. Check your downloads.");
  }, [doc, pages, texts, shown, answers, fixKey, workKey, stands]);

  const onStyle = useCallback(
    (s: FractionStyle) => {
      stop();
      setCursor(null);
      setPressed(null);
      setStyle(s);
      setLive(
        s === "teacher"
          ? "Fractions are now said like four fourths."
          : "Fractions are now said like four over four.",
      );
      void e.restyle(s);
    },
    [e, stop],
  );

  const onAnswer = useCallback((id: string, text: string | null, guess = false) => {
    stop(); // the words after this one just changed
    setCursor(null);
    setPressed(null);
    setPicks((a) => {
      const next = { ...a };
      delete next[id]; // so the newest answer is always last
      if (text) next[id] = { text, guess };
      return next;
    });
    setLive(text ? `Done. It will say: ${text}.` : "Cleared. Pick again.");
  }, [stop]);

  const say = useCallback(
    (text: string) => {
      stop();
      setCursor(null);
      setPressed(null);
      setLive(text);
      setNoVoice(false);
      stopVoice.current = sayOnce(text, undefined, onSilent);
    },
    [stop, onSilent],
  );

  // ---- a piece of math on the page ----
  const ownWords = useMemo(() => {
    const map = new Map<string, string>();
    for (const l of today) for (const p of l.pieces) if (p.mathId && !map.has(p.mathId)) map.set(p.mathId, p.text);
    return map;
  }, [today]);
  const ownText = useCallback((id: string) => ownWords.get(id) ?? "", [ownWords]);

  // once the page has played or the switch says Today, every piece of math wears what it says in the current mode, so the
  // page still shows Today against Fixed after the voice stops
  const wearing = (heard || mode === "today") && !explore;
  const tagWords = useCallback(
    (r: Reading) => {
      if (mode === "today") return ownText(r.id) || "nothing";
      const w = fixedWords(r, answers, ownText(r.id));
      return w.unsure ? "can't tell yet" : w.text;
    },
    [mode, answers, ownText],
  );
  const tags = useMemo(
    () =>
      wearing
        ? Object.fromEntries(
            shown.map((r) => [
              r.id,
              tagWords(r),
            ]),
          )
        : null,
    [wearing, shown, tagWords],
  );

  const onMathPress = useStable(
    (r: Reading) => {
      stop();
      setCursor(null);
      setExplore(null);
      setTouched(true);
      setNoVoice(false);
      const own = ownText(r.id) || "nothing";
      const w = mode === "today" ? { text: own, unsure: false } : fixedWords(r, answers, own);
      const spoken = w.unsure ? `I can't tell yet. The file says: ${w.text}.` : w.text;
      setPressed({ id: r.id, page: r.page, words: w.text, unsure: w.unsure, mode });
      setLive(spoken);
      stopVoice.current = sayOnce(
        spoken,
        () => setPressed((p) => (p?.id === r.id ? null : p)),
        onSilent,
      );
    },
  );

  const onMathKey = useStable(
    (r: Reading, ev: React.KeyboardEvent<HTMLButtonElement>) => {
      const k = ev.key as Key;
      if (r.status !== "ok" && !answers[r.id] && k === "Enter") {
        ev.preventDefault();
        if (quick) flushSync(() => setQuick(false)); // its card is in the list
        const card = document.getElementById(`pl-need-${r.id}`);
        card?.focus();
        card?.scrollIntoView({
          block: "center",
          behavior: reduced ? "auto" : "smooth",
        });
        return;
      }
      // the teacher typed these words because my shape of it was in doubt or missing, so there is nothing sure to go inside of
      if (k === "Enter" && (isAdded(r.id) || (picks[r.id] && !picks[r.id].guess))) {
        ev.preventDefault();
        return onMathPress(r);
      }
      const inside = explore?.id === r.id;
      if (!EXPLORE_KEYS.includes(k) || (!inside && k !== "Enter")) return;
      ev.preventDefault();
      stop();
      setCursor(null);
      setPressed(null);
      setTouched(true);
      setNoVoice(false);
      const res = step(
        r.tree as MathNode,
        inside ? explore.path : null,
        k,
        style,
      );
      setExplore(res.path ? { id: r.id, path: res.path, say: res.say } : null);
      setLive(res.say);
      stopVoice.current = sayOnce(res.say, undefined, onSilent);
    },
  );

  const onMathBlur = useCallback(
    (r: Reading) => setExplore((x) => (x?.id === r.id ? null : x)),
    [],
  );

  // ---- "Add math it missed": point at a spot, say what it is, and it goes into the same PDF ----
  const skipPages = useMemo(() => pages.flatMap((p, i) => (p?.failed ? [i + 1] : [])), [pages]);
  const held = useRef<{ page: number; top: number; height: number } | null>(null); // where the page was before its margins came or went
  const holdPage = (page: number) => {
    const r = document.querySelector(`.pl-leaf[data-leaf="${page}"] .pl-page`)?.getBoundingClientRect();
    held.current = r ? { page, top: r.top, height: r.height } : null;
  };
  const back = useRef(""); // the button the keyboard goes back to
  const openAdd = useStable((page: number, from: string, edit: Added | null, first: AddSpot | null = null) => {
    if (!doc) return;
    stop();
    setCursor(null);
    setPressed(null);
    setExplore(null);
    setTouched(true);
    holdPage(page);
    setAdding({ page, spot: edit ? fromPdf(doc.infos[page - 1], edit.box) : first, edit, lastId: null, from, asked: first && unreadKey(page, first) });
  });
  const closeAdd = useStable(() => {
    if (!adding) return;
    holdPage(adding.page);
    // "Next" may have led to another page: the keyboard goes to that page's button, not back to the first one
    back.current = adding.from.startsWith("pl-show-") ? `pl-show-${adding.page}` : adding.from;
    const left = adding.asked;
    if (left) setPassed((was) => [...was.filter((k) => k !== left), left]);
    setAdding(null);
    setSaveFirst(false);
  });
  const onAddHere = useStable((page: number) => openAdd(page, `pl-add-page-${page}`, null));
  // the spots I can't read on one page, each with its turn among those the teacher left as they are (-1: not looked at yet)
  const turnsOn = useCallback((page: number) => {
    const all = shownPages[page - 1]?.facts.unread;
    return doc && all?.length ? inOrder(doc.infos[page - 1], all).map((spot) => ({ page, spot, passed: passed.indexOf(unreadKey(page, spot)) })) : [];
  }, [doc, passed, shownPages]);
  const onShow = useStable((page: number) => openAdd(page, `pl-show-${page}`, null, turnsOn(page).sort((a, b) => a.passed - b.passed)[0]?.spot ?? null));
  // the next spot I can't read: on the page the teacher is on, then on the pages after it, then from the start. One that
  // was left as it is comes back only after all the others.
  const nextUnread = useMemo(() => {
    if (!adding || adding.spot) return null;
    const all = shownPages.flatMap((_, i) => turnsOn(i + 1));
    const fresh = all.filter((s) => s.passed < 0);
    return fresh.find((s) => s.page >= adding.page) ?? fresh[0] ?? all.sort((a, b) => a.passed - b.passed)[0] ?? null;
  }, [adding, turnsOn, shownPages]);
  const onSpot = useStable((page: number, spot: AddSpot | null) => setAdding((a) => {
    if (!a) return a;
    const isUnread = spot && doc && inOrder(doc.infos[page - 1], shownPages[page - 1]?.facts.unread ?? []).some((s) => unreadKey(page, s) === unreadKey(page, spot));
    // while a box is only being moved it is still about the same spot
    return { ...a, asked: isUnread ? unreadKey(page, spot) : a.spot && a.asked, page, spot, edit: a.edit && { ...a.edit, page } };
  }));
  const toWords = useCallback(() => (document.getElementById("pl-add-words") ?? document.getElementById("pl-add-title"))?.focus({ preventScroll: true }), []);
  const isAdding = !!adding;
  useLayoutEffect(() => {
    // while a page is being pointed at it shows whole: it grows under the teacher, so it is put back where it was
    const was = held.current;
    held.current = null;
    const el = was && document.querySelector<HTMLElement>(`.pl-leaf[data-leaf="${was.page}"] .pl-page`);
    if (was && el) {
      const r = el.getBoundingClientRect();
      const top = was.top >= 0 && was.top < window.innerHeight * 0.6 ? was.top : was.top < 0 && was.top > -was.height ? (was.top / was.height) * r.height : SCROLL_MARGIN_PX;
      // on a phone the page rests on the panel, so as much of it shows as can
      const panel = isAdding && window.innerWidth < WIDE_PX ? document.querySelector(".pl-add")?.getBoundingClientRect().top : undefined;
      const to = window.scrollY + (panel ? Math.max(r.bottom - panel, r.top - SCROLL_MARGIN_PX) : r.top - top);
      window.scrollTo(0, to);
    }
    if (isAdding || !back.current) return;
    // "Show me" goes away with the last spot on its page: then on to the button that adds more there
    const page = back.current.startsWith("pl-show-") ? back.current.slice("pl-show-".length) : "";
    const opener = [back.current, ...(page ? [`pl-add-page-${page}`, "pl-add-side"] : [])].map((id) => document.getElementById(id)).find((el) => el?.offsetParent);
    back.current = "";
    if (!opener) return void headline.current?.focus({ preventScroll: true });
    if (opener.closest(".pl-more")) scrollToEl(opener, true, window.innerHeight * 0.4);
    opener.focus({ preventScroll: true });
  }, [isAdding]);
  // the box stays in sight: on a phone the panel lies over the lower part of the page, and it grows as it fills
  const spotKey = adding?.spot ? `${adding.page}|${adding.spot.join(",")}` : "";
  useEffect(() => {
    const panel = document.querySelector<HTMLElement>(".pl-add");
    if (!spotKey || !panel) return;
    const show = () => {
      const box = document.querySelector<HTMLElement>(".pl-add-box")?.getBoundingClientRect();
      if (!box) return;
      const floor = (window.innerWidth < WIDE_PX ? panel.getBoundingClientRect().top : window.innerHeight) - LAND_MARGIN_PX;
      const roof = SCROLL_MARGIN_PX;
      const by = box.bottom > floor ? Math.min(box.bottom - floor, box.top - roof) : box.top < roof ? box.top - roof : 0;
      if (Math.abs(by) < STILL_PX) return;
      window.scrollTo(0, window.scrollY + by);
    };
    const size = new ResizeObserver(show); // runs once at the start too
    size.observe(panel);
    return () => size.disconnect();
  }, [spotKey]);

  const lookUnder = useCallback(
    (page: number, box: Rect) => {
      const here = added.filter((a) => a.page === page && a.id !== adding?.edit?.id).map(forEngine);
      return withOpen(doc!, skipPages, () => lookAt(doc!.id, page, box, all.filter((r) => r.page === page), answers, here, style, LOOK_TIMEOUT_MS)).then(
        async (look) => ((await drawnThere(doc!.pdf, page, look.marks)) ? look : notSure(look)),
      );
    },
    [doc, skipPages, all, answers, added, adding?.edit?.id, style],
  );
  const around = adding
    ? JSON.stringify([style, all.filter((r) => r.page === adding.page).map((r) => [r.id, answers[r.id]]), added.filter((a) => a.page === adding.page && a.id !== adding.edit?.id).map(forEngine)])
    : "";
  const phrase = useCallback(
    (kind: PhraseKind, parts: string[]) => withOpen(doc!, skipPages, () => phraseFor(doc!.id, kind, parts, style, LOOK_TIMEOUT_MS)).then((r) => r.words),
    [doc, skipPages, style],
  );
  const notWritten = failedKey === fixKey || noReader;
  const awaited = useRef(""); // the piece whose place in the PDF has not been said yet
  const onSavePiece = useStable((piece: Omit<Added, "id">) => {
    const edit = adding?.edit;
    const id = edit?.id ?? nextId(added, piece.page);
    const next = { ...piece, id };
    // removed from the finish list while it was being changed: saving puts it back with the new words
    const there = added.some((a) => a.id === id);
    setUndo({ added, words: there ? "Undo the change" : "Undo the last one" });
    setAdded(there ? added.map((a) => (a.id === id ? next : a)) : [...added, next]);
    awaited.current = id;
    setSaveFirst(false);
    setLive(`${there ? "Changed" : "Added"}. It will say: ${piece.words}.`);
    if (edit) closeAdd();
    else setAdding((a) => a && { ...a, spot: null, lastId: id, asked: null });
  });
  const onRemovePiece = useStable((id: string) => {
    const gone = added.find((a) => a.id === id);
    if (!gone) return;
    stop();
    setCursor(null);
    setPressed(null);
    setUndo({ added, words: "Put it back" });
    awaited.current = "";
    setAdded(added.filter((a) => a.id !== id));
    setLive(`Removed: ${gone.words}.`);
    document.getElementById("pl-added-title")?.focus({ preventScroll: true });
  });
  const onUndo = useStable(() => {
    if (!undo) return;
    stop();
    setCursor(null);
    setPressed(null);
    awaited.current = "";
    setAdded(undo.added);
    setUndo(null);
    setAdding((a) => a && { ...a, lastId: null });
    setLive("Undone.");
    document.getElementById(adding ? "pl-add-title" : "pl-added-title")?.focus({ preventScroll: true });
  });
  // a piece the PDF can't take is said out loud too, never only shown
  useEffect(() => {
    if (!(report || notWritten) || !awaited.current) return;
    const no = notWritten ? NOT_WRITTEN : report!.added_skipped?.find((x) => x.id === awaited.current)?.why;
    awaited.current = "";
    setLive(no ? `It is in the web copy only. ${whyNot(no)}` : "It is in the PDF.");
  }, [report, notWritten]);
  const lastPiece = added.find((a) => a.id === adding?.lastId);
  const lastNo = report?.added_skipped?.find((x) => x.id === lastPiece?.id);
  const last = lastPiece
    ? { words: lastPiece.words, status: lastNo || notWritten ? ("web" as const) : report ? ("in" as const) : ("writing" as const), why: notWritten ? NOT_WRITTEN : lastNo?.why }
    : null;

  // answers live in this page only: leaving, by any way out, asks once until they are in a saved file
  const answered = Object.keys(picks).length + added.length > 0 && kept !== workKey;
  const ask = !answered ? "" : saved?.key === fixKey ? LEAVE_SOME : LEAVE;
  useEffect(() => {
    unsaved.current = ask;
    if (!ask) return;
    const leave = (ev: BeforeUnloadEvent) => {
      ev.preventDefault();
      ev.returnValue = true; // Chrome before 119 asks only with this
    };
    // a link to another page of this site does not unload the window, so it asks here
    const link = (ev: MouseEvent) => {
      const a = (ev.target as Element).closest?.<HTMLAnchorElement>("a[href]");
      if (!a || a.target === "_blank" || a.hasAttribute("download") || ev.metaKey || ev.ctrlKey || ev.shiftKey || a.origin !== location.origin || a.pathname === location.pathname) return;
      if (window.confirm(ask)) return;
      ev.preventDefault();
      ev.stopPropagation();
    };
    // the browser's own Back to another page of this site: Chrome lets a page ask, other browsers may not
    const back = (ev: Event) => {
      const to = ev as Event & { navigationType: string; destination: { url: string; sameDocument: boolean } };
      if (to.navigationType !== "traverse" || !to.cancelable || !to.destination.sameDocument || new URL(to.destination.url).pathname === location.pathname) return;
      if (!window.confirm(ask)) to.preventDefault();
    };
    const history = (window as Window & { navigation?: EventTarget }).navigation;
    history?.addEventListener("navigate", back);
    window.addEventListener("beforeunload", leave);
    window.addEventListener("click", link, true);
    return () => {
      window.removeEventListener("beforeunload", leave);
      window.removeEventListener("click", link, true);
      history?.removeEventListener("navigate", back);
    };
  }, [ask]);

  const again = useCallback(() => {
    if (unsaved.current && !window.confirm(unsaved.current)) return;
    clean();
    toTile.current = true;
    e.reset();
    setLive("Ready for another worksheet.");
  }, [e, clean]);

  const jump = useCallback(
    (id: string) => {
      const el = document.getElementById(id);
      if (!el) return;
      scrollToEl(el, reduced);
      el.focus({ preventScroll: true });
    },
    [reduced],
  );

  const goQuick = useStable((on: boolean) => {
    if (on) {
      // half-typed words would be gone for good: back to them instead. A wide screen has room for the panel, so it stays open there.
      const typing = [...document.querySelectorAll<HTMLElement>("[data-typed]")].find((el) => window.innerWidth < WIDE_PX || !el.closest(".pl-add"));
      if (typing) {
        const inPanel = !!typing.closest(".pl-add");
        setSaveFirst(inPanel);
        typing.scrollIntoView({ block: inPanel ? "nearest" : "center", behavior: "auto" });
        typing.focus({ preventScroll: true });
        setLive(inPanel ? "Add these words or press Cancel first. Then you can check my guesses." : "You typed words here. Use them or clear them first. Then you can check my guesses.");
        return;
      }
      hush(); // on a small screen the voice's bar would lie over the pictures, and so would the panel for math I missed
      if (adding && window.innerWidth < WIDE_PX) {
        closeAdd();
        held.current = null; // the page and the keyboard go to my guesses, not back to where the panel was opened
        back.current = "";
      }
      setQuickNote(resultNote); // one press changes two spoken lines otherwise, and the count would talk over each new guess
      setQuickRun((n) => n + 1);
    }
    setQuick(on);
  });

  /** From the finish to what is still open: straight into my guesses when there are enough of them to go through. */
  const checkGuesses = useStable(() => {
    // already open, maybe far up the page: it starts again at the first guess still open, in sight
    if (openGuesses(unsure, answers) >= (quick ? 1 : QUICK_FROM)) goQuick(true);
    else jump("pl-needs-title");
  });

  const example = useMemo(() => {
    const typed = Object.entries(picks).flatMap(([id, p]) => (p.guess ? [] : id)); // the last one typed is last
    const notInPdf = new Set([...(report?.added_skipped ?? []).map((x) => x.id), ...shown.flatMap((r) => (hasNoPlace(r) ? r.id : []))]);
    const inPdf = notInPdf.size ? fixedLines.filter((l) => !l.pieces.some((x) => x.mathId && notInPdf.has(x.mathId))) : fixedLines;
    return reading ? null : pickExample(today, inPdf, typed, stands.tagged);
  }, [reading, today, fixedLines, picks, stands.tagged, report, shown]);
  const marks = useMemo(() => pageMarks(shownPages, count, answers), [shownPages, count, answers]);
  const toPage = useCallback(
    (page: number) => {
      jump(`pl-page-${page}`);
      // the math that needs you is far down the page: that is what comes into view, not the top of the page
      const label = document.getElementById(`pl-page-${page}`);
      const unsureOne = label?.parentElement?.querySelector<HTMLElement>('[data-unsure]');
      if (!label || !unsureOne) return;
      const below = unsureOne.getBoundingClientRect().bottom - label.getBoundingClientRect().top;
      if (below > window.innerHeight * UNSURE_IN_VIEW) scrollToEl(unsureOne, reduced, window.innerHeight * 0.45);
    },
    [jump, reduced],
  );

  const cueId = useMemo(
    () => (!touched && !wearing && doc ? cueTarget(doc.texts, all) : null),
    [touched, wearing, doc, all],
  );
  const dockFloats = useDockFloats(dockSlot, playing && !isAdding);
  const canPlay = today.length > 0 || fixedLines.length > 0;

  // ---- screens ----
  const liveRegion = (
    <>
      <div
        className="sr-only"
        role="status"
        aria-live="polite"
        data-testid="status"
      >
        {live}
      </div>
      <div
        className="sr-only"
        role="status"
        aria-live="polite"
        aria-atomic="false" // an answer changes the first part only, so the second is not said again each time
        data-testid="result-status"
      >
        <span>{quick ? quickNote : resultNote}</span>
        {resultNote && !reading && all.length > 0 && <span> {MISS}</span>}
      </div>
    </>
  );
  const hint = (
    <p id="pl-math-hint" className="sr-only">
      Space to hear it. Enter to go inside, arrows to move, Escape to come out.
    </p>
  );

  if (e.problem) {
    return (
      <div className="pl-root">
        {liveRegion}
        <div
          className="pl-problem"
          ref={problemRef}
          tabIndex={-1}
          role="alert"
          data-testid="problem"
        >
          <h1 className="pl-problem-title">{e.problem.message}</h1>
          {e.problem.hint && <p className="pl-sub">{e.problem.hint}</p>}
          {several && <p className="pl-sub">{ONE_AT_A_TIME}</p>}
          <div className="pl-problem-actions">
            {e.problem.offerSample && (
              <button
                type="button"
                className="pl-btn pl-btn-big"
                onClick={() => void startSample()}
                data-testid="problem-sample"
              >
                {opening === "sample" ? "Opening the New York page…" : "Use the New York page"}
              </button>
            )}
            <button
              type="button"
              className="pl-btn-quiet pl-btn-big"
              onClick={again}
              data-testid="problem-again"
            >
              Try another file
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="pl-root" data-dragging={dragging || undefined}>
        {liveRegion}
        <Hero
          onChoose={onChoose}
          onSample={() => void startSample()}
          onIntent={e.warm}
          dragging={dragging}
          opening={opening}
        />
      </div>
    );
  }

  const needs = (
    <Needs
      items={unsure}
      answers={answers}
      crops={crops}
      noPicture={noPicture}
      webOnlyIds={stands.tagLeft.flatMap((t) => t.ids)}
      keptIds={stands.kept}
      onHear={say}
      onHush={hush}
      onAnswer={onAnswer}
      key={docKey}
      quick={quick}
      quickRun={quickRun}
      onQuick={goQuick}
      onLive={setLive}
      onJump={jump}
    />
  );
  const finish = (
    <Finish
      added={
        <AddedList
          added={added}
          skipped={report ? (report.added_skipped ?? []) : notWritten ? added.map((a) => ({ id: a.id, why: NOT_WRITTEN })) : null}
          many={many}
          onAdd={reading || !canAdd ? null : () => openAdd(Math.max(1, pageInView()), "pl-add-finish", null)}
          onHear={say}
          onEdit={(a) => openAdd(a.page, `pl-change-${a.id}`, a)}
          onRemove={onRemovePiece}
          onUndo={undo && !adding ? onUndo : null}
          undoWords={undo?.words ?? ""}
        />
      }
      example={example}
      now={stands}
      count={count}
      reading={reading}
      rereading={!reading && !doc.sample && (engine === "loading" || engine === "reading")}
      writing={engine === "ready"}
      coming={percent}
      fixReady={!!pdfNow}
      fixError={failedKey === fixKey ? fixError : noReader ? NO_READER_HERE : null}
      style={style}
      onStyle={onStyle}
      saved={saved?.key === fixKey ? saved.say : null}
      onPdf={onPdf}
      onWeb={onWeb}
      onAgain={again}
      guesses={openGuesses(unsure, answers)}
      onCheck={checkGuesses}
    />
  );

  return (
    <div
      className="pl-root pl-open"
      data-working={working || undefined}
      data-mode={mode}
      data-playing={playing || cursor ? true : undefined}
      data-voice={playing || undefined}
      data-adding={adding ? true : undefined}
    >
      {liveRegion}
      {hint}
      <div className="pl-grid">
        <div className="pl-top">
          <aside className="pl-side">
            <Steps at={finishInView ? 3 : 2} />
            <p className="pl-file">
              {doc.sample
                ? "New York 2023, Grade 3 math test, page 8"
                : doc.name}
            </p>
            <h1
              ref={headline}
              tabIndex={-1}
              className={adding ? "sr-only" : "pl-title"}
              data-testid="headline"
            >
              {title}
            </h1>
            {adding && (
              <AddMath
                key={adding.edit?.id ?? "new"}
                pdf={doc.pdf}
                infos={doc.infos}
                texts={doc.texts}
                page={adding.page}
                spot={adding.spot}
                editing={adding.edit}
                last={last}
                next={nextUnread}
                begun={passed.length > 0}
                phrase={phrase}
                lookUnder={lookUnder}
                around={around}
                onSpot={onSpot}
                onHear={say}
                onSave={onSavePiece}
                onUndo={undo ? onUndo : null}
                saveFirst={saveFirst}
                onClose={closeAdd}
                onLive={setLive}
              />
            )}
            {sub && (
              <p className="pl-sub" data-testid="sub">
                {sub}
              </p>
            )}
            {several && (
              <p className="pl-sub" data-testid="one-at-a-time">
                {ONE_AT_A_TIME}
              </p>
            )}
            {added.length > 0 && (
              <p className="pl-sub" data-testid="sub-added">
                You added {added.length}.
              </p>
            )}
            {working && engine === "loading" && (
              <div className="pl-boot" aria-hidden="true" data-testid="boot">
                {[1, 2, 3].map((k) => (
                  <span key={k} data-done={(e.progress?.step ?? 0) > k || undefined} data-now={(e.progress?.step ?? 1) === k || undefined} />
                ))}
              </div>
            )}
            {many && (
              <div className="pl-counter" data-testid="page-counter">
                <p>{reading ? (engine === "reading" && e.readingPage ? `Reading page ${e.readingPage} of ${count}` : `${count} pages to read`) : `Read ${count - stands.failed.length} of ${count} pages`}</p>
                <div className="pl-bar" role="progressbar" aria-label="Pages read" aria-valuemin={0} aria-valuemax={count} aria-valuenow={ready}>
                  <span style={{ transform: `scaleX(${ready / count})` }} />
                </div>
              </div>
            )}
            {e.check && (
              <p className="pl-check" data-testid="check">
                {e.check}
              </p>
            )}
            <div className="pl-side-controls">
              <Controls
                playing={playing}
                ready={canPlay}
                mode={mode}
                onPlay={onPlay}
                onMode={onMode}
                caption={caption}
                quiet={many}
              />
              {noVoice && (
                <p className="pl-novoice" data-testid="no-voice">
                  {NO_VOICE}
                </p>
              )}
            </div>
            {canAdd && !adding && (
              <button type="button" id="pl-add-side" className="pl-btn-quiet pl-add-side" onClick={() => openAdd(many ? Math.max(1, pageInView()) : 1, "pl-add-side", null)} data-testid="add-open">
                Add math it missed
              </button>
            )}
            {many && (firstMath > 1 || !reading) && (
              <div className="pl-jumps">
                {reading && firstMath > 1 && (
                  <button type="button" className="pl-btn-quiet" onClick={() => jump(`pl-page-${firstMath}`)} onFocus={() => (onJump.current = true)} onBlur={(ev) => (onJump.current = !ev.relatedTarget)} data-testid="jump-math">
                    See the first math, on page {firstMath}
                  </button>
                )}
                {!reading && left > 0 && (
                  <button type="button" className="pl-btn-quiet" onClick={() => jump("pl-needs-title")} data-testid="jump-needs">
                    Answer the {left === 1 ? "one" : left} I can&apos;t tell
                  </button>
                )}
                {!reading && (
                  <button type="button" className="pl-btn-quiet" onClick={() => jump("pl-finish-title")} data-testid="jump-finish">
                    Go to the downloads
                  </button>
                )}
              </div>
            )}
            {many && <PageMap key={docKey} marks={marks} onPick={toPage} testId="map" />}
          </aside>

          <div className="pl-pages" aria-label="Your worksheet">
            {doc.infos.map((info, i) => {
              const page = shownPages[i];
              const inside = explore ? page?.readings.find((r) => r.id === explore.id) : undefined;
              return (
                <PageView
                  key={`${docKey}-${info.n}`}
                  pdf={doc.pdf}
                  info={info}
                  state={stateOf(page)}
                  numbered={many}
                  items={doc.texts[i].items}
                  readings={page?.readings ?? NO_READINGS}
                  answers={answers}
                  drawings={page?.facts.drawings ?? NO_DRAWINGS}
                  unread={page?.facts.unread ?? NO_UNREAD}
                  now={now?.page === info.n ? now : null}
                  explore={explore && inside ? { id: explore.id, rect: partRect(inside, explore.path), say: explore.say } : null}
                  cueId={cueId}
                  tags={tags}
                  tagMode={mode}
                  adding={isAdding}
                  spot={adding?.page === info.n ? adding.spot : null}
                  onAdd={onAddHere}
                  onShow={onShow}
                  onSpot={onSpot}
                  onSpotDone={toWords}
                  onMathKey={onMathKey}
                  onMathPress={onMathPress}
                  onMathBlur={onMathBlur}
                />
              );
            })}
          </div>

          <div className="pl-dock-slot" ref={dockSlot}>
            <div className="pl-dock" data-away={isAdding || undefined} data-floats={dockFloats || undefined} inert={isAdding || undefined}>
              <Controls
                playing={playing}
                ready={canPlay}
                mode={mode}
                onPlay={onPlay}
                onMode={onMode}
                caption={caption}
                dock
                found={many && !reading && all.length ? (
                  <>
                    {all.length} found.{" "}
                    {left > 0 && (
                      <button type="button" onClick={() => jump("pl-needs-title")} data-testid="dock-needs">
                        Answer the {left === 1 ? "one" : left} I can&apos;t tell
                      </button>
                    )}
                  </>
                ) : null}
              />
              {many && <PagesButton key={docKey} marks={marks} onPick={toPage} />}
            </div>
          </div>
        </div>

        <div className="pl-more" ref={setMoreEl}>
          {needs}
          {finish}
        </div>
      </div>
    </div>
  );
}
