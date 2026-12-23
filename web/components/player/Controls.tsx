"use client";
import type { Mode } from "./script";

export interface ControlsProps {
  playing: boolean;
  ready: boolean;
  mode: Mode;
  onPlay: () => void;
  onMode: (m: Mode) => void;
  /** the line being read, split around the current word */
  caption: { before: string; word: string; after: string; note?: boolean } | null;
  dock?: boolean;
  /** says nothing until the voice reads (a long file has its map in that place) */
  quiet?: boolean;
}

/** One big play control and the one switch. The switch can flip mid-play and carries on from the same spot. */
export function Controls({ playing, ready, mode, onPlay, onMode, caption, dock, quiet }: ControlsProps) {
  const id = dock ? "dock" : "side";
  const says = caption?.note ? "My note" : mode === "today" ? "The file says" : "Fixed";
  return (
    <div className={dock ? "pl-controls pl-controls-dock" : "pl-controls"} data-mode={mode}>
      <button
        type="button"
        className="pl-play"
        onClick={onPlay}
        disabled={!ready}
        aria-label={playing ? "Pause" : mode === "today" ? "Play the page the way the file says it today" : "Play the page, fixed"}
        data-testid={dock ? "play-dock" : "play"}
        data-playing={playing || undefined}
      >
        <span className="pl-play-icon" aria-hidden="true">
          {playing ? (
            <svg viewBox="0 0 24 24" width="100%" height="100%"><rect x="6" y="5" width="4.2" height="14" rx="1.2" /><rect x="13.8" y="5" width="4.2" height="14" rx="1.2" /></svg>
          ) : (
            <svg viewBox="0 0 24 24" width="100%" height="100%"><path d="M8 5.2v13.6a1 1 0 0 0 1.5.86l11-6.8a1 1 0 0 0 0-1.72l-11-6.8A1 1 0 0 0 8 5.2z" /></svg>
          )}
        </span>
        {!dock && <span className="pl-play-text">{playing ? "Pause" : "Play the page"}</span>}
      </button>

      <div className="pl-switch" role="radiogroup" aria-label="Which version to hear" data-mode={mode}>
        <span className="pl-switch-thumb" aria-hidden="true" />
        {(["today", "fixed"] as const).map((m) => (
          <button
            key={m}
            type="button"
            role="radio"
            aria-checked={mode === m}
            tabIndex={mode === m ? 0 : -1}
            className="pl-switch-opt"
            data-testid={`mode-${m}-${id}`}
            onClick={() => onMode(m)}
            onKeyDown={(e) => {
              if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
                e.preventDefault();
                const next = mode === "today" ? "fixed" : "today";
                onMode(next);
                const sib = e.currentTarget.parentElement?.querySelector<HTMLButtonElement>(`[data-testid="mode-${next}-${id}"]`);
                sib?.focus();
              }
            }}
          >
            {m === "today" ? "Today" : "Fixed"}
          </button>
        ))}
      </div>

      {dock && caption && (
        <p className="pl-caption pl-caption-dock" aria-hidden="true" data-testid="caption-dock">
          <span className="pl-caption-tag">{says}</span>
          {caption.before}
          <mark className="pl-caption-word">{caption.word}</mark>
          {caption.after}
        </p>
      )}

      {!dock && (
        <p className="pl-caption" aria-hidden="true" data-testid="caption">
          {caption ? (
            <>
              <span className="pl-caption-tag">{says}</span>
              {caption.before}
              <mark className="pl-caption-word">{caption.word}</mark>
              {caption.after}
            </>
          ) : quiet ? null : (
            <span className="pl-caption-idle">
              {mode === "today" ? "Today: the words in the order the file stores them." : "Fixed: top to bottom, with every fraction said out loud."}
            </span>
          )}
        </p>
      )}
    </div>
  );
}
