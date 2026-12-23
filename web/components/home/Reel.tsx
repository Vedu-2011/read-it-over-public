"use client";
import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { clamp01, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection } from "@/lib/motion/load";
import { scrollToY } from "@/lib/motion/lenis";
import { sayLines } from "@/lib/hear";
import reel from "@/lib/reel.json";
import shapes from "@/lib/reel-shapes.json";

interface Shape { box: number[]; marks: { i: number; ch: string; d: string }[]; rest?: string }
const SHAPES = shapes as unknown as Record<string, Shape>;
type Tile = (typeof reel.tiles)[number];
/** Five of the traced expressions, small ones and wide ones in turn. All eight stay in reel.json. */
const SHOWN = ["ny2023g5-p10-e4", "ny2023g8-p12-e2", "ny2023g8-p9-e4", "ma2021g8-p6-e1", "ny2023g6-p10-e1"];
const TILES: Tile[] = SHOWN.map((id) => reel.tiles.find((t) => t.id === id)!);
/** Clay marks between expressions, clear of the words. Keyed by the tile before the gap. */
const CLAY: Record<number, string> = { 0: "two", 2: "five", 3: "x" };
const CLAY_AT = Object.keys(CLAY).map((k) => (Number(k) + 1) / SHOWN.length);
const wordStarts = (text: string) => [...text.matchAll(/\S+/g)].map((m) => m.index);

/** On a phone a compact expression shows whole; one longer than this (width over height) runs past the edge and slides. */
const LONG = 3;

/** The real printed expression, traced from the released PDF. */
function Expression({ id }: { id: string }) {
  const { box: [x0, y0, x1, y1], marks, rest } = SHAPES[id];
  const ratio = (x1 - x0) / (y1 - y0);
  return (
    <svg className="rl-eq" viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} style={{ "--ratio": ratio.toFixed(3), "--phone-w": ratio > LONG ? "168vw" : "84vw" } as CSSProperties} aria-hidden="true">
      {marks.map((m) => <path key={m.i} d={m.d} fillRule="evenodd" />)}
      {rest && <path d={rest} fillRule="evenodd" />}
    </svg>
  );
}

/** One real expression: as printed, the words, and what the file stores. Press anywhere on it to hear it. */
function TileItem({ t, at, clay, onPress }: { t: Tile; at: number | null; clay?: string; onPress: () => void }) {
  const playing = at !== null;
  const starts = wordStarts(t.words);
  return (
    <li className="rl-tile" data-playing={playing} data-clay={!!clay}>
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
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {clay && <img className={`rl-clay is-${clay}`} src={`/depth/${clay}.webp`} alt="" width={1000} height={1000} loading="lazy" decoding="async" />}
    </li>
  );
}

/** Scroll five: real expressions from released, non-frozen state tests, each about half the screen tall, sliding past. */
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

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion()) return;
    const track = el.querySelector<HTMLElement>(".rl-track")!;
    const clay = [...el.querySelectorAll<HTMLElement>(".rl-clay")];
    const parts = [...el.querySelectorAll<HTMLElement>(".rl-tile")].map((li) => ({ li, eq: li.querySelector<SVGElement>(".rl-eq")!, text: [...li.querySelectorAll<HTMLElement>(".rl-say, .rl-meta")], left: 0, wide: 0, mid: 0, lean: 1 }));
    let dist = 0;
    let at = 0;
    const paint = () => {
      const W = window.innerWidth;
      // nearer than the row on a computer, so it slides faster, and it turns as it goes
      const tall = W < window.innerHeight;
      clay.forEach((img, i) => {
        const past = at - CLAY_AT[i];
        img.style.transform = `translate3d(${past * (tall ? 20 : -34)}vw, ${past * (tall ? 14 : 34) * (i % 2 ? -1 : 1)}vh, 0) rotate(${past * (i % 2 ? 90 : -90)}deg)`;
      });
      track.style.transform = `translate3d(${-at * dist}px, 0, 0)`;
      // the printed math runs a little ahead of its words and leans with the slide, so each one has weight
      parts.forEach(({ eq, text, left, wide, mid, lean }, i) => {
        // an expression wider than the screen slides past while its words stay in view
        const hold = wide > W ? Math.max(0, Math.min(wide - W, at * dist - left)) : 0;
        text.forEach((el) => { el.style.transform = hold ? `translate3d(${hold}px, 0, 0)` : ""; });
        const off = Math.max(-1, Math.min(1, (mid - at * dist - W / 2) / W));
        eq.style.transform = `translate3d(${off * 6}vw, ${off * off * (i % 2 ? 4 : -4)}vh, 0) rotate(${off * lean * (i % 2 ? -7 : 7)}deg)`;
      });
    };
    const measure = () => {
      dist = Math.max(0, track.scrollWidth - window.innerWidth);
      parts.forEach((q) => { q.left = q.li.offsetLeft; q.wide = q.li.offsetWidth; q.mid = q.left + q.wide / 2; q.lean = Math.min(1, (0.3 * window.innerWidth) / q.wide); }); // a wide one leans less, so its ends stay off the words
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
      clay.forEach((img) => { img.style.transform = ""; });
      parts.forEach((q) => { [q.eq, ...q.text].forEach((el) => { el.style.transform = ""; }); });
    };
  }, []);

  // keep a focused expression on screen: the row only moves with the page's own scroll
  const onFocus = useCallback((e: React.FocusEvent<HTMLElement>) => {
    const li = (e.target as HTMLElement).closest<HTMLElement>(".rl-tile");
    const el = root.current;
    const track = el?.querySelector<HTMLElement>(".rl-track");
    // a press also focuses; only the keyboard should move the page
    if (!li || !el || !track || prefersReducedMotion() || !(e.target as HTMLElement).matches(":focus-visible")) return;
    const box = li.getBoundingClientRect();
    if (box.left >= 0 && box.right <= window.innerWidth && Math.abs(el.getBoundingClientRect().top) < el.offsetHeight) return;
    const dist = track.scrollWidth - window.innerWidth;
    const p = clamp01((li.offsetLeft + li.offsetWidth / 2 - window.innerWidth / 2) / dist);
    scrollToY(el.getBoundingClientRect().top + window.scrollY + p * (el.offsetHeight - window.innerHeight), 0.9);
  }, []);

  return (
    <section ref={root} className="rl" aria-labelledby="rl-title">
      <div className="rl-pin">
        <div className="rl-track">
          <div className="rl-head">
            <h2 id="rl-title" className="rl-h">More from real tests.</h2>
            <p className="rl-sub">Each one is cut from a released New York or Massachusetts test. Press one to hear the words Read It Over writes.</p>
          </div>
          <ul className="rl-row" onFocus={onFocus}>
            {TILES.map((t, i) => <TileItem key={t.id} t={t} clay={CLAY[i]} at={playing?.id === t.id ? playing.at : null} onPress={() => press(t)} />)}
          </ul>
        </div>
      </div>
    </section>
  );
}
