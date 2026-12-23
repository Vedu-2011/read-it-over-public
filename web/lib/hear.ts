"use client";
import { speechSupported } from "./speak";

/** What the released file stores for Question 16, in its own order (docs/evidence/reading-order-p9-before.txt). */
export const FILE_SAYS = "Which fraction is equivalent to ? 4 4 A 2 1 B 2 2 C 4 1 D 4 2";
/** What the fixed file says (the Formula tags Read It Over writes, teacher style). */
export const FIXED_SAYS = "Which fraction is equivalent to four fourths? A, two over one. B, two halves. C, four over one. D, four halves.";

/** The hero press: the stem as stored, then the fixed reading. */
export const HERO_BEFORE = "Which fraction is equivalent to ? 4 4";
export const HERO_AFTER = "Which fraction is equivalent to four fourths?";

function pickVoice(): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis.getVoices();
  const english = voices.filter((v) => v.lang?.toLowerCase().startsWith("en"));
  return english.find((v) => v.localService && v.lang === "en-US") || english.find((v) => v.localService) || english[0] || null;
}

export interface Line {
  text: string;
  /** Called once when the voice reaches this character (or a timed guess if the voice sends no word events). */
  at?: { char: number; run: () => void };
}

const MS_PER_CHAR = 68;

/** Plays the timed motion with no voice: used when the device has no voice, or the voice fails before it starts. */
function playOnTimer(lines: Line[], timers: ReturnType<typeof setTimeout>[], isStopped: () => boolean, finish: () => void) {
  let t = 0;
  lines.forEach((l) => {
    if (l.at) { const a = l.at; timers.push(setTimeout(() => !isStopped() && a.run(), t + a.char * MS_PER_CHAR)); }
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
  const voice = pickVoice();
  let started = false;
  let fellBack = false;
  const onFail = () => {
    if (started || fellBack) { finish(); return; }
    // the voice failed before saying anything (no voices installed, synthesis error): keep the motion going
    fellBack = true;
    synth.cancel();
    playOnTimer(lines, timers, isStopped, finish);
  };
  liveUtterances = lines.map((l, i) => {
    const u = new SpeechSynthesisUtterance(l.text);
    if (voice) u.voice = voice;
    u.lang = voice?.lang || "en-US";
    u.rate = 0.92;
    let fired = false;
    const fire = () => { if (!fired && !stopped && !fellBack) { fired = true; l.at?.run(); } };
    u.onstart = () => {
      started = true;
      if (l.at) { const at = l.at; timers.push(setTimeout(fire, (at.char * MS_PER_CHAR) / u.rate + 250)); }
    };
    if (l.at) { const at = l.at; u.onboundary = (e) => { if (e.charIndex >= at.char) fire(); }; }
    u.onerror = onFail;
    if (i === lines.length - 1) u.onend = () => { if (!fellBack) finish(); };
    return u;
  });
  liveUtterances.forEach((u) => synth.speak(u));
  stop = () => { finish(); synth.cancel(); };
  current = stop;
  return stop;
}
