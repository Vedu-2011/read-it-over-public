"use client";
import { pickVoice, speechSupported, VOICES_CHECK_MS, VOICES_WAIT_MS, voicesPending } from "./voice";

/** What the released file stores for Question 16, in its own order (docs/evidence/reading-order-p9-before.txt). */
export const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
/** What the fixed file says (the Formula tags Read It Over writes, teacher style). */
export const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";

/** The hero press: the stem as stored, then the fixed reading. */
export const HERO_BEFORE = "Which fraction is equivalent to ? 4 4";
export const HERO_AFTER = "Which fraction is equivalent to four fourths?";

export interface Line {
  text: string;
  /** Called once when the voice reaches this character (or a timed guess if the voice sends no word events). */
  at?: { char: number; run: () => void };
  /** Called at the start of each word with its character offset (timed guesses if the voice sends no word events). */
  onWord?: (char: number) => void;
}

const MS_PER_CHAR = 68;
/** A voice that has not started by now is not coming: play the motion without it. */
const VOICE_WAIT_MS = 2500;

const wordStarts = (text: string) => [...text.matchAll(/\S+/g)].map((m) => m.index);

/** Fires onWord on a clock, for voices that never say where they are. `ok` turns the guesses off once real events come. */
function guessWords(l: Line, rate: number, from: number, timers: ReturnType<typeof setTimeout>[], ok: () => boolean) {
  wordStarts(l.text).forEach((c) => timers.push(setTimeout(() => { if (ok()) l.onWord?.(c); }, from + (c * MS_PER_CHAR) / rate)));
}

/** Plays the timed motion with no voice: used when the device has no voice, or the voice fails before it starts. */
function playOnTimer(lines: Line[], timers: ReturnType<typeof setTimeout>[], isStopped: () => boolean, finish: () => void) {
  let t = 0;
  lines.forEach((l) => {
    if (l.at) { const a = l.at; timers.push(setTimeout(() => !isStopped() && a.run(), t + a.char * MS_PER_CHAR)); }
    if (l.onWord) guessWords(l, 1, t, timers, () => !isStopped());
    t += l.text.length * MS_PER_CHAR + 400;
  });
  timers.push(setTimeout(finish, t));
}

/** Utterances kept here so the browser cannot garbage-collect them mid-sentence (then onend never fires). */
let liveUtterances: SpeechSynthesisUtterance[] = [];

/** Says the lines one after another with the browser's own synthetic voice. Only ever called from a button press.
 *  Returns a stop function. `onDone` runs once at the end or on stop. */
let current: (() => void) | null = null;

export function sayLines(lines: Line[], onDone: () => void): () => void {
  current?.(); // one voice at a time across the whole page
  let stopped = false;
  const isStopped = () => stopped;
  const timers: ReturnType<typeof setTimeout>[] = [];
  const finish = () => {
    if (stopped) return;
    stopped = true;
    timers.forEach(clearTimeout);
    liveUtterances = [];
    if (current === stop) current = null;
    onDone();
  };
  let stop = finish;
  if (!speechSupported()) {
    // no voice on this device: still play the motion on a timer, so the press is never dead
    playOnTimer(lines, timers, isStopped, finish);
    current = stop;
    return stop;
  }
  const synth = window.speechSynthesis;
  synth.cancel();
  let started = false;
  let fellBack = false;
  const onFail = () => {
    // stopped lines report an error too, and by then another line may be speaking or the timer may be playing this one
    if (stopped || fellBack) return;
    if (started) { finish(); return; }
    // the voice failed before saying anything (no voices installed, synthesis error): keep the motion going
    fellBack = true;
    synth.cancel();
    playOnTimer(lines, timers, isStopped, finish);
  };
  const begin = (waited: number) => {
    if (stopped) return;
    if (waited < VOICES_WAIT_MS && voicesPending()) {
      timers.push(setTimeout(() => begin(waited + VOICES_CHECK_MS), VOICES_CHECK_MS));
      return;
    }
    const voice = pickVoice();
    if (!voice) return onFail();
    liveUtterances = lines.map((l, i) => {
      const u = new SpeechSynthesisUtterance(l.text);
      u.voice = voice;
      u.lang = voice.lang;
      u.rate = 0.92;
      let fired = false;
      const fire = () => { if (!fired && !stopped && !fellBack) { fired = true; l.at?.run(); } };
      let heardWord = false;
      u.onstart = () => {
        started = true;
        if (l.onWord) guessWords(l, u.rate, 250, timers, () => !heardWord && !stopped && !fellBack);
        if (l.at) { const at = l.at; timers.push(setTimeout(fire, (at.char * MS_PER_CHAR) / u.rate + 250)); }
      };
      u.onboundary = (e) => {
        if (stopped || (e.name && e.name !== "word")) return;
        heardWord = true;
        l.onWord?.(e.charIndex);
        if (l.at && e.charIndex >= l.at.char) fire();
      };
      u.onerror = onFail;
      if (i === lines.length - 1) u.onend = () => { if (!fellBack) finish(); };
      return u;
    });
    liveUtterances.forEach((u) => synth.speak(u));
    timers.push(setTimeout(() => { if (!started && !fellBack) onFail(); }, VOICE_WAIT_MS));
  };
  begin(0);
  stop = () => { finish(); synth.cancel(); };
  current = stop;
  return stop;
}
