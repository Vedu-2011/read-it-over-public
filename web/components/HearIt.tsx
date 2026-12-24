"use client";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { CHOICES, FIXED_GROUPS, TODAY_GROUPS } from "@/lib/q16";
import { speak } from "@/lib/speak";
import { speechSupported } from "@/lib/voice";
import { phraseIndex, toWords, type Word } from "@/lib/words";
import { FractionSnap, type SnapState, type SnapTone } from "./FractionSnap";
import { MathFrac } from "./MathFrac";

type Mode = "today" | "fixed";

const noopSubscribe = () => () => {};

const today = toWords(TODAY_GROUPS);
const fixed = toWords(FIXED_GROUPS);
const SNAP_AT = phraseIndex(fixed.words, "four fourths") + 1; // the snap lands on "fourths"

function Transcript({ mode, words, groups, now, label, id }: { mode: Mode; words: Word[]; groups: string[]; now: number | null; label: string; id: string }) {
  return (
    <div className="surface p-5 sm:p-6" data-testid={`transcript-${mode}`}>
      <h3 id={id} className="mb-2 text-[1rem] font-medium text-[var(--ink-2)]">
        {label}
      </h3>
      <p className={`text-[1.35rem] leading-[1.55] sm:text-[1.6rem] ${mode === "today" ? "" : "text-[var(--ink)]"}`} aria-labelledby={id}>
        {groups.map((_, gi) => (
          <span key={gi} className={mode === "today" ? "mr-5 inline-block" : "mr-2"}>
            {words.map((w, wi) =>
              w.group === gi ? (
                <span key={wi}>
                  <span className={`word ${now === wi ? (mode === "today" ? "word-now-today" : "word-now-fixed") : ""}`} data-word={wi}>
                    {w.text}
                  </span>{" "}
                </span>
              ) : null,
            )}
          </span>
        ))}
      </p>
    </div>
  );
}

export function HearIt() {
  const [playing, setPlaying] = useState<Mode | null>(null);
  const [now, setNow] = useState<number | null>(null);
  const [snap, setSnap] = useState<{ state: SnapState; tone: SnapTone }>({ state: "stacked", tone: "page" });
  const supported = useSyncExternalStore(noopSubscribe, speechSupported, () => true);
  const stopRef = useRef<(() => void) | null>(null);

  useEffect(() => () => stopRef.current?.(), []);

  const play = useCallback(
    (mode: Mode) => {
      stopRef.current?.();
      if (playing === mode) {
        setPlaying(null);
        setNow(null);
        return;
      }
      const src = mode === "today" ? today : fixed;
      setPlaying(mode);
      setNow(null);
      setSnap({ state: "flat", tone: mode });
      stopRef.current = speak(src.text, src.words, {
        onWord: (i) => {
          setNow(i);
          if (mode === "fixed" && i >= SNAP_AT) setSnap({ state: "stacked", tone: "fixed" });
        },
        onEnd: () => {
          setPlaying(null);
          setNow(null);
          if (mode === "fixed") setSnap({ state: "stacked", tone: "fixed" });
          stopRef.current = null;
        },
      });
    },
    [playing],
  );

  const nowToday = playing === "today" ? now : null;
  const nowFixed = playing === "fixed" ? now : null;
  const flat = snap.state === "flat";

  const question = useMemo(
    () => (
      <p className="font-display text-[clamp(2.3rem,5.6vw,5.4rem)] font-extrabold !leading-[1.32] text-[var(--ink)]" data-testid="question">
        Which fraction is equivalent to{" "}
        <span className="whitespace-nowrap">
          <span className="sr-only">
            <MathFrac n={4} d={4} />?
          </span>
          <FractionSnap state={snap.state} tone={snap.tone} />
        </span>
      </p>
    ),
    [snap],
  );

  return (
    <section aria-labelledby="q16-heading" className="mt-10 sm:mt-14">
      <h2 id="q16-heading" className="text-[1.05rem] font-medium text-[var(--ink-2)]">
        Question 16 from New York’s released 2023 Grade 3 math test
      </h2>
      <div className="mt-2">{question}</div>
      <p className="sr-only" aria-live="polite">
        {flat && playing === "today" ? "The fraction is shown the way the file stores it: 4, question mark, 4." : ""}
      </p>
      <ul className="mt-4 flex flex-wrap gap-x-10 gap-y-4 text-[clamp(1.7rem,3.2vw,2.5rem)]" aria-label="Answer choices">
        {CHOICES.map((c) => (
          <li key={c.letter} className="flex items-center gap-3">
            <span className="font-display font-extrabold">{c.letter}</span>
            <MathFrac n={c.n} d={c.d} className="text-[1.3em]" />
          </li>
        ))}
      </ul>

      <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:items-center">
        <button type="button" className="btn btn-ink text-[1.15rem]" aria-describedby="voice-note" onClick={() => play("today")} disabled={!supported} data-testid="hear-today">
          <PlayIcon playing={playing === "today"} />
          {playing === "today" ? "Stop" : "Hear it today"}
        </button>
        <button type="button" className="btn btn-cobalt text-[1.15rem]" aria-describedby="voice-note" onClick={() => play("fixed")} disabled={!supported} data-testid="hear-fixed">
          <PlayIcon playing={playing === "fixed"} />
          {playing === "fixed" ? "Stop" : "Hear it fixed"}
        </button>
      </div>
      <p id="voice-note" className="mt-3 text-[0.98rem] text-[var(--ink-2)]">
        {supported
          ? "A synthetic voice reading the file's text. Nothing plays until you press."
          : "This browser has no built-in voice, so read the two transcripts below."}
      </p>

      <div className="mt-10 grid gap-4 lg:grid-cols-2">
        <Transcript mode="today" words={today.words} groups={TODAY_GROUPS} now={nowToday} label="Today, the file's text says" id="t-today" />
        <Transcript mode="fixed" words={fixed.words} groups={FIXED_GROUPS} now={nowFixed} label="After Read It Over, it says" id="t-fixed" />
      </div>
    </section>
  );
}

function PlayIcon({ playing }: { playing: boolean }) {
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" fill="currentColor">
      {playing ? <rect x="3" y="3" width="12" height="12" rx="2" /> : <path d="M4 2.8v12.4c0 .7.8 1.2 1.4.8l9.6-6.2a1 1 0 0 0 0-1.6L5.4 2c-.6-.4-1.4 0-1.4.8Z" />}
    </svg>
  );
}
