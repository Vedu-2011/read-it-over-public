"use client";
import { wordAt, type Word } from "./words";

export interface SpeakHandlers {
  onWord: (index: number) => void;
  onEnd: () => void;
}

const FALLBACK_DELAY_MS = 700; // if the voice sends no word events by then, step the highlight on a timer
const MS_PER_CHAR = 62;
const MS_PER_WORD = 140;

export function speechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

function pickVoice(): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis.getVoices();
  const english = voices.filter((v) => v.lang?.toLowerCase().startsWith("en"));
  return (
    english.find((v) => v.localService && v.lang === "en-US") ||
    english.find((v) => v.localService) ||
    english[0] ||
    null
  );
}

// Speaks `text` with the browser's built-in synthetic voice and reports which word is being said.
// Returns a stop function. Nothing here ever runs without a button press.
export function speak(text: string, words: Word[], handlers: SpeakHandlers): () => void {
  const synth = window.speechSynthesis;
  synth.cancel();
  const u = new SpeechSynthesisUtterance(text);
  const voice = pickVoice();
  if (voice) u.voice = voice;
  u.lang = voice?.lang || "en-US";
  u.rate = 0.9;

  let sawBoundary = false;
  let stopped = false;
  let timer: ReturnType<typeof setTimeout> | null = null;

  const clear = () => {
    if (timer) clearTimeout(timer);
    timer = null;
  };
  const stepTimer = (i: number) => {
    if (stopped || sawBoundary || i >= words.length) return;
    handlers.onWord(i);
    const ms = (words[i].text.length * MS_PER_CHAR + MS_PER_WORD) / u.rate;
    timer = setTimeout(() => stepTimer(i + 1), ms);
  };

  u.onstart = () => {
    handlers.onWord(0);
    timer = setTimeout(() => {
      if (!sawBoundary) stepTimer(0);
    }, FALLBACK_DELAY_MS);
  };
  u.onboundary = (e) => {
    if (e.name && e.name !== "word") return;
    sawBoundary = true;
    clear();
    handlers.onWord(wordAt(words, e.charIndex));
  };
  const finish = () => {
    if (stopped) return;
    stopped = true;
    clear();
    handlers.onEnd();
  };
  u.onend = finish;
  u.onerror = finish;
  synth.speak(u);

  return () => {
    finish();
    synth.cancel();
  };
}
