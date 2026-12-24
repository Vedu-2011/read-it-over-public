"use client";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { sayLines } from "@/lib/hear";
import reel from "@/lib/reel.json";
import shapes from "@/lib/reel-shapes.json";

interface Shape { box: number[]; marks: { i: number; ch: string; d: string }[]; rest?: string }
const SHAPES = shapes as unknown as Record<string, Shape>;
type Tile = (typeof reel.tiles)[number];
/** Five of the traced expressions, small ones and wide ones in turn. All eight stay in reel.json. */
const SHOWN = ["ny2023g5-p10-e4", "ny2023g8-p12-e2", "ny2023g8-p9-e4", "ny2023g5-p21-e3", "ny2023g6-p10-e1"];
const TILES: Tile[] = SHOWN.map((id) => reel.tiles.find((t) => t.id === id)!);
const wordStarts = (text: string) => [...text.matchAll(/\S+/g)].map((m) => m.index);

/** All five are drawn at one scale, so a fraction is the same size in every row; the widest fills its column. */
const WIDEST = Math.max(...TILES.map((t) => SHAPES[t.id].box[2] - SHAPES[t.id].box[0]));

/** The real printed expression, traced from the released PDF. */
function Expression({ id }: { id: string }) {
  const { box: [x0, y0, x1, y1], marks, rest } = SHAPES[id];
  return (
    <svg className="rl-eq" viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} style={{ "--share": ((x1 - x0) / WIDEST).toFixed(4) } as CSSProperties} aria-hidden="true">
      {marks.map((m) => <path key={m.i} d={m.d} fillRule="evenodd" />)}
      {rest && <path d={rest} fillRule="evenodd" />}
    </svg>
  );
}

/** One real expression: as printed, the words, and what the file stores. Press anywhere on it to hear it. */
function TileItem({ t, at, onPress }: { t: Tile; at: number | null; onPress: () => void }) {
  const playing = at !== null;
  const starts = wordStarts(t.words);
  return (
    <li className="rl-tile" data-playing={playing}>
      <button type="button" className="rl-btn" data-testid="reel-tile" onClick={onPress} aria-pressed={playing}>
        <span className="sr-only">Hear: </span>
        <span className="rl-eq-box"><Expression id={t.id} /></span>
        <span className="rl-side">
          <span className="rl-say">
            <span className="rl-dot" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="26" height="26">
                {playing ? <rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor" /> : <path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor" />}
              </svg>
            </span>
            <span className="rl-words">
              {t.words.split(" ").map((w, i) => <span key={i} data-said={playing && starts[i] <= at}>{w} </span>)}
            </span>
          </span>
          <span className="rl-meta">
            <span>The file stores: <b>{t.stored}</b></span>
            <span>{t.label}</span>
          </span>
        </span>
      </button>
    </li>
  );
}

/** Scroll five: real expressions from released, non-frozen state tests, one whole expression a row with its words beside it. */
export function Reel() {
  const [playing, setPlaying] = useState<{ id: string; at: number } | null>(null);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  const press = (t: Tile) => {
    const same = playing?.id === t.id;
    stop.current?.();
    if (same) return;
    setPlaying({ id: t.id, at: -1 });
    stop.current = sayLines([{ text: t.words, onWord: (at) => setPlaying({ id: t.id, at }) }], () => {
      stop.current = null;
      setPlaying((p) => (p?.id === t.id ? null : p));
    });
  };

  return (
    <section className="rl" aria-labelledby="rl-title">
      <div className="rl-head">
        <h2 id="rl-title" className="rl-h">More from real tests.</h2>
        <p className="rl-sub">Each one is cut from a released New York test. Press one to hear the words Read It Over writes.</p>
      </div>
      <ul className="rl-row">
        {TILES.map((t) => <TileItem key={t.id} t={t} at={playing?.id === t.id ? playing.at : null} onPress={() => press(t)} />)}
      </ul>
    </section>
  );
}
