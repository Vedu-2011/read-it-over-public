"use client";
import { useWide } from "@/lib/motion/useWide";
import { useEffect, useRef, useState } from "react";
import { isWideScreen, prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";
import { sayLines } from "@/lib/hear";
import reel from "@/lib/reel.json";

interface Tile {
  id: string;
  label: string;
  words: string;
  stored: string;
  size: number[];
}

const TILES: Tile[] = reel.tiles;

/** One real expression: the crop from the released test, what the file stores, and the words. Press to hear it. */
function TileCard({ t, playing, onPress }: { t: Tile; playing: boolean; onPress: () => void }) {
  return (
    <li className="rl-tile" data-playing={playing || undefined}>
      <button type="button" className="rl-btn" data-testid="reel-tile" onClick={onPress} aria-pressed={playing}>
        <span className="sr-only">Hear: </span>
        <span className="rl-crop">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`/reel/${t.id}.png`} alt="" width={t.size[0]} height={t.size[1]} loading="lazy" />
          <span className="rl-dot" aria-hidden="true">
            {playing ? (
              <svg viewBox="0 0 24 24" width="20" height="20"><rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor" /></svg>
            ) : (
              <svg viewBox="0 0 24 24" width="20" height="20"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor" /></svg>
            )}
          </span>
        </span>
        <span className="rl-words">{t.words}</span>
        <span className="rl-meta">
          <span className="rl-file">The file stores: <b>{t.stored}</b></span>
          <span className="rl-src">{t.label}</span>
        </span>
      </button>
    </li>
  );
}

/** Scroll five: a sideways row of real expressions from released, non-frozen state tests. */
export function Reel() {
  const root = useRef<HTMLElement>(null);
  const [playing, setPlaying] = useState<string | null>(null);
  const stop = useRef<(() => void) | null>(null);
  useEffect(() => () => stop.current?.(), []);

  const press = (t: Tile) => {
    if (playing === t.id) {
      stop.current?.();
      return;
    }
    setPlaying(t.id);
    stop.current = sayLines([{ text: t.words }], () => {
      stop.current = null;
      setPlaying((p) => (p === t.id ? null : p));
    });
  };

  const wide = useWide();
  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !wide) return;
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      const row = el.querySelector<HTMLElement>(".rl-row")!;
      const dist = () => Math.max(0, row.scrollWidth - window.innerWidth + 64);
      const track = gsap.to(row, {
        x: () => -dist(),
        ease: "none",
        scrollTrigger: { trigger: el, start: "top top", end: () => `+=${dist()}`, pin: ".rl-pin", scrub: 0.5, invalidateOnRefresh: true },
      });
      // each tile swings up into place as it reaches the middle, then settles back as it leaves
      gsap.utils.toArray<HTMLElement>(".rl-tile").forEach((tile, i) => {
        const tilt = i % 2 ? -1 : 1;
        gsap.timeline({
          scrollTrigger: { trigger: tile, containerAnimation: track, start: "left right", end: "right left", scrub: true },
        })
          .fromTo(tile, { scale: 0.86, rotate: 6 * tilt, yPercent: 10 }, { scale: 1, rotate: 0, yPercent: 0, ease: "power2.out" })
          .to(tile, { scale: 0.9, rotate: -4 * tilt, yPercent: -5, ease: "power2.in" });
      });
    }, el);
    return () => ctx.revert();
  }, [wide]);

  // keep a focused tile on screen while the row is pinned and moved by scroll
  const onFocus = (e: React.FocusEvent<HTMLElement>) => {
    const li = (e.target as HTMLElement).closest(".rl-tile");
    if (!li || !isWideScreen()) return;
    const r = li.getBoundingClientRect();
    if (r.left < 0 || r.right > window.innerWidth) window.scrollBy({ top: r.left - window.innerWidth / 3 });
  };

  return (
    <section ref={root} className="rl" aria-labelledby="rl-title">
      <div className="rl-pin">
        <div className="rl-head">
          <h2 id="rl-title" className="rl-h">More from real tests.</h2>
          <p className="rl-sub">Each one is cut from a released New York or Massachusetts test. Press one to hear the words Read It Over writes.</p>
        </div>
        <ul className="rl-row" onFocus={onFocus}>
          {TILES.map((t) => (
            <TileCard key={t.id} t={t} playing={playing === t.id} onPress={() => press(t)} />
          ))}
        </ul>
      </div>
    </section>
  );
}
