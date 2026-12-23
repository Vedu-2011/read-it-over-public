"use client";
import { useEffect, useRef, useState } from "react";
import { sayLines } from "@/lib/hear";

interface Props {
  text: string;
  label: string;
  tone?: "dark" | "light" | "cobalt";
  className?: string;
  onFocus?: () => void;
  testId?: string;
  /** Character offset of each word as it is spoken, then null when the voice stops. */
  onWord?: (char: number | null) => void;
}

/** A round play button that reads `text` with the computer's own synthetic voice. Press again to stop. */
export function PlayButton({ text, label, tone = "light", className = "", onFocus, testId, onWord }: Props) {
  const [playing, setPlaying] = useState(false);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  const press = () => {
    if (playing) {
      stop.current?.();
      return;
    }
    setPlaying(true);
    stop.current = sayLines([{ text, onWord }], () => {
      stop.current = null;
      setPlaying(false);
      onWord?.(null);
    });
  };

  return (
    <button type="button" className={`play play-${tone} ${className}`} onClick={press} onFocus={onFocus} aria-pressed={playing} data-testid={testId}>
      <span className="play-dot" aria-hidden="true">
        {playing ? (
          <svg viewBox="0 0 24 24" width="22" height="22"><rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor" /></svg>
        ) : (
          <svg viewBox="0 0 24 24" width="22" height="22"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor" /></svg>
        )}
      </span>
      <span className="play-label">{playing ? "Stop" : label}</span>
    </button>
  );
}
