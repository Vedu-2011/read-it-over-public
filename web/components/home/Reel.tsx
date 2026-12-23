"use client";
import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { useWide } from "@/lib/motion/useWide";
import { clamp01, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { scrollToY } from "@/lib/motion/lenis";
import { sayLines } from "@/lib/hear";
import reel from "@/lib/reel.json";
import shapes from "@/lib/reel-shapes.json";
import { Depth } from "./Depth";

interface Shape { box: number[]; marks: { i: number; ch: string; d: string }[]; rest?: string }
const SHAPES = shapes as unknown as Record<string, Shape>;
type Tile = (typeof reel.tiles)[number];
const TILES: Tile[] = reel.tiles;
/** The clay marks behind slide this far while the row in front slides about four times as far. */
const FAR_VW = 150;
const wordStarts = (text: string) => [...text.matchAll(/\S+/g)].map((m) => m.index);

/** The real printed expression, traced from the released PDF. */
function Expression({ id }: { id: string }) {
  const { box: [x0, y0, x1, y1], marks, rest } = SHAPES[id];
  return (
    <svg className="rl-eq" viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} style={{ "--ratio": ((x1 - x0) / (y1 - y0)).toFixed(3) } as CSSProperties} aria-hidden="true">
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
        <Expression id={t.id} />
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
      </button>
    </li>
  );
}

/** Scroll five: real expressions from released, non-frozen state tests, each about a third of the screen tall, sliding past. */
export function Reel() {
  const root = useRef<HTMLElement>(null);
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

  const wide = useWide();
  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !wide) return;
    const track = el.querySelector<HTMLElement>(".rl-track")!;
    const far = el.querySelector<HTMLElement>(".rl-far")!;
    const parts = [...el.querySelectorAll<HTMLElement>(".rl-tile")].map((li) => ({ li, eq: li.querySelector<SVGElement>(".rl-eq")!, mid: 0 }));
    let dist = 0;
    let at = 0;
    const paint = () => {
      const W = window.innerWidth;
      far.style.transform = `translate3d(${-at * FAR_VW}vw, 0, 0)`;
      track.style.transform = `translate3d(${-at * dist}px, 0, 0)`;
      // the printed math runs a little ahead of its words and leans with the slide, so each one has weight
      parts.forEach(({ eq, mid }, i) => {
        const off = Math.max(-1, Math.min(1, (mid - at * dist - W / 2) / W));
        eq.style.transform = `translate3d(${off * 9}vw, ${off * off * (i % 2 ? 5 : -5)}vh, 0) rotate(${off * (i % 2 ? -7 : 7)}deg)`;
      });
    };
    const measure = () => {
      dist = Math.max(0, track.scrollWidth - window.innerWidth);
      parts.forEach((q) => { q.mid = q.li.offsetLeft + q.li.offsetWidth / 2; });
      paint();
    };
    measure();
    document.fonts?.ready.then(measure);
    window.addEventListener("resize", measure);
    const unscrub = scrubSection(el, 0.45, (p) => { at = p; paint(); });
    return () => {
      window.removeEventListener("resize", measure);
      unscrub();
      track.style.transform = "";
      far.style.transform = "";
      parts.forEach((q) => { q.eq.style.transform = ""; });
    };
  }, [wide]);

  // keep a focused expression on screen: the row only moves with the page's own scroll
  const onFocus = useCallback((e: React.FocusEvent<HTMLElement>) => {
    const li = (e.target as HTMLElement).closest<HTMLElement>(".rl-tile");
    const el = root.current;
    const track = el?.querySelector<HTMLElement>(".rl-track");
    if (!li || !el || !track || !wide || prefersReducedMotion()) return;
    const box = li.getBoundingClientRect();
    if (box.left >= 0 && box.right <= window.innerWidth && Math.abs(el.getBoundingClientRect().top) < el.offsetHeight) return;
    const dist = track.scrollWidth - window.innerWidth;
    const p = clamp01((li.offsetLeft + li.offsetWidth / 2 - window.innerWidth / 2) / dist);
    scrollToY(el.getBoundingClientRect().top + window.scrollY + p * (el.offsetHeight - window.innerHeight), 0.9);
  }, [wide]);

  return (
    <section ref={root} className="rl" aria-labelledby="rl-title">
      <div className="rl-pin">
        <div className="rl-far">
          <Depth pieces={[
            { glyph: "two", drift: 0.3, style: { width: "50vw", left: "62vw", top: "-14vh", rotate: "12deg" } },
            { glyph: "root", drift: 0.5, style: { width: "54vw", left: "128vw", bottom: "-30vh", rotate: "-10deg" } },
            { glyph: "four", drift: 0.3, style: { width: "50vw", left: "192vw", top: "-20vh", rotate: "9deg" } },
          ]} />
        </div>
        <div className="rl-track">
          <div className="rl-head">
            <h2 id="rl-title" className="rl-h">More from real tests.</h2>
            <p className="rl-sub">Each one is cut from a released New York or Massachusetts test. Press one to hear the words Read It Over writes.</p>
          </div>
          <ul className="rl-row" onFocus={onFocus}>
            {TILES.map((t) => <TileItem key={t.id} t={t} at={playing?.id === t.id ? playing.at : null} onPress={() => press(t)} />)}
          </ul>
        </div>
      </div>
    </section>
  );
}
