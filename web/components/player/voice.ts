"use client";
// Reads lines one after another with the browser's own synthetic voice and reports the word being said.
// If the device has no voice, or the voice sends no word events, the highlight steps on a timer, so play is never dead.
// Nothing here runs without a press.
import type { Line, Spot } from "./script";

export interface Cursor extends Spot {
  /** character range of the current word inside the piece */
  from: number;
  to: number;
}

export interface ReaderEvents {
  onWord: (c: Cursor) => void;
  onEnd: () => void;
  /** the lines ran out but more pages are on their way: the voice waits for them */
  onWait?: () => void;
  /** the voice never started: the words keep lighting up on a timer, without sound */
  onSilent?: () => void;
}

const MS_PER_CHAR = 58;
const MS_PER_WORD = 120;
const LINE_GAP_MS = 260;
const START_WAIT_MS = 1100; // voice never started by then: use the timer for the rest of the play
const BOUNDARY_WAIT_MS = 650; // voice started but sends no word events: step words on a timer until it ends
const RATE = 0.95;

const MAX_MISSED_STARTS = 2; // a voice that fails to start this many plays in a row is treated as missing
let missedStarts = 0;

function canSpeak(): boolean {
  return missedStarts < MAX_MISSED_STARTS && typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

/** Only a voice that lives on this device. Some browsers also list voices that send the words to a server, and a
 *  worksheet never leaves this computer, so those are never used: with no local voice the words light up in silence. */
function pickVoice(): SpeechSynthesisVoice | null {
  const local = window.speechSynthesis.getVoices().filter((v) => v.localService && v.lang?.toLowerCase().startsWith("en"));
  return local.find((v) => v.lang === "en-US") || local[0] || null;
}

const VOICES_WAIT_MS = 1000;
const VOICES_CHECK_MS = 50;
/** Browsers hand over the list of voices a moment after they are first asked, so ask as soon as the page opens. */
export function askForVoices() {
  if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.getVoices();
}

interface WordSpan {
  piece: number;
  from: number;
  to: number;
  at: number; // char offset in the spoken text
}

function wordsOf(line: Line, fromPiece: number): { text: string; offset: number; words: WordSpan[] } {
  const offset = line.pieces[fromPiece]?.start ?? 0;
  const text = line.text.slice(offset);
  const words: WordSpan[] = [];
  line.pieces.forEach((p, pi) => {
    if (pi < fromPiece) return;
    const re = /\S+/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(p.text))) words.push({ piece: pi, from: m.index, to: m.index + m[0].length, at: p.start - offset + m.index });
  });
  return { text, offset, words };
}

/** The lines to read. A long worksheet is still being read while the voice plays, so lines can be added at the end. */
export interface LineSource {
  at: (i: number) => Line | undefined;
  /** true once no more lines will come */
  done: () => boolean;
}
const WAIT_FOR_PAGE_MS = 200;

let alive: SpeechSynthesisUtterance[] = []; // kept so the browser cannot collect an utterance mid-sentence

/** Plays from `spot` to the end. Returns stop(). */
export function readFrom(from: Line[] | LineSource, spot: Spot, ev: ReaderEvents): () => void {
  const source: LineSource = Array.isArray(from) ? { at: (i) => from[i], done: () => true } : from;
  let waiting = false;
  let stopped = false;
  let silentPlay = false; // the voice missed its start in this play: the rest of this play runs on the timer
  let timers: ReturnType<typeof setTimeout>[] = [];
  const later = (fn: () => void, ms: number) => timers.push(setTimeout(() => !stopped && fn(), ms));
  const clearTimers = () => {
    timers.forEach(clearTimeout);
    timers = [];
  };

  const goSilent = () => {
    silentPlay = true;
    ev.onSilent?.();
  };

  const sayLine = (li: number, fromPiece: number) => {
    if (stopped) return;
    const line = source.at(li);
    if (!line) {
      if (source.done()) {
        stopped = true;
        ev.onEnd();
        return;
      }
      if (!waiting) ev.onWait?.();
      waiting = true;
      later(() => sayLine(li, 0), WAIT_FOR_PAGE_MS);
      return;
    }
    waiting = false;
    const { text, words } = wordsOf(line, fromPiece);
    if (!words.length) return sayLine(li + 1, 0);
    let done = false;
    let lastWord = -1;
    const show = (wi: number) => {
      if (wi <= lastWord && wi !== 0) return;
      lastWord = wi;
      const w = words[Math.min(wi, words.length - 1)];
      ev.onWord({ line: li, piece: w.piece, from: w.from, to: w.to });
    };
    const next = () => {
      if (done || stopped) return;
      done = true;
      clearTimers();
      later(() => sayLine(li + 1, 0), LINE_GAP_MS);
    };
    const stepWords = (wi: number) => {
      if (stopped || done) return;
      if (wi >= words.length) return;
      show(wi);
      const len = words[wi].to - words[wi].from;
      later(() => stepWords(wi + 1), (len * MS_PER_CHAR + MS_PER_WORD) / RATE);
    };
    const onTimer = () => {
      // timer only: step every word, then move on
      let t = 0;
      words.forEach((w, wi) => {
        later(() => show(wi), t);
        t += ((w.to - w.from) * MS_PER_CHAR + MS_PER_WORD) / RATE;
      });
      later(next, t);
    };

    show(0);
    if (silentPlay || !canSpeak()) return onTimer();
    const voice = pickVoice();
    if (!voice) {
      goSilent();
      return onTimer();
    }

    const synth = window.speechSynthesis;
    const u = new SpeechSynthesisUtterance(text);
    u.voice = voice;
    u.lang = voice.lang;
    u.rate = RATE;
    let started = false;
    let sawBoundary = false;
    u.onstart = () => {
      started = true;
      missedStarts = 0;
      later(() => {
        if (!sawBoundary) stepWords(1);
      }, BOUNDARY_WAIT_MS);
    };
    u.onboundary = (e) => {
      if (e.name && e.name !== "word") return;
      sawBoundary = true;
      let wi = 0;
      for (let k = words.length - 1; k >= 0; k--) if (e.charIndex >= words[k].at) { wi = k; break; }
      show(wi);
    };
    u.onend = next;
    u.onerror = (e) => {
      if (stopped || (e as SpeechSynthesisErrorEvent).error === "interrupted" || (e as SpeechSynthesisErrorEvent).error === "canceled") return;
      next();
    };
    alive = [...alive.slice(-6), u];
    synth.speak(u);
    later(() => {
      if (started || done) return;
      missedStarts++;
      // detach first: some browsers fire the old line's end on cancel, which would skip ahead
      u.onstart = u.onboundary = u.onend = u.onerror = null;
      synth.cancel();
      goSilent();
      onTimer();
    }, START_WAIT_MS);
  };

  const begin = (waited: number) => {
    if (waited < VOICES_WAIT_MS && canSpeak() && !window.speechSynthesis.getVoices().length) later(() => begin(waited + VOICES_CHECK_MS), VOICES_CHECK_MS);
    else sayLine(spot.line, spot.piece);
  };
  begin(0);

  return () => {
    if (stopped) return;
    stopped = true;
    clearTimers();
    if (canSpeak()) window.speechSynthesis.cancel();
  };
}

/** Says one short thing (a fraction, a part of it). Returns stop(). */
export function sayOnce(text: string, onEnd?: () => void, onSilent?: () => void): () => void {
  if (!text) return () => {};
  const line: Line = { page: 0, text, pieces: [{ text, page: 0, rect: [0, 0, 0, 0], start: 0 }] };
  return readFrom([line], { line: 0, piece: 0 }, { onWord: () => {}, onEnd: () => onEnd?.(), onSilent });
}
