"use client";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { PIN_QUERY, useWide } from "@/lib/motion/useWide";
import { clamp01, prefersReducedMotion } from "@/lib/motion/env";
import { getLenis, scrollToY } from "@/lib/motion/lenis";
import { scrubSection } from "@/lib/motion/load";
import { setTone } from "@/lib/motion/tone";
import { FILE_SAYS, FIXED_SAYS } from "@/lib/hear";
import { FOUND } from "@/lib/q16-scene";
import { AT_FIXED, CUT, makeFilm, type Film } from "@/lib/q16-film";
import { CHOICES, FILE_WORDS, PAGE_H, PAGE_W, fileWordAt, fixedGroupAt } from "@/lib/q16-order";
import { MathFrac } from "@/components/MathFrac";
import { PlayButton } from "./PlayButton";
import { FixedRows, StoredRows } from "./Q16Rows";

const SCRUB_LAG_S = 0.45;
const MAX_DPR = 2;
const GLOW_PER_FRAME = 0.18;
const AT_FILE_WORD = 6;
const FOLLOW_LERP = 0.055;
const JUMP_S = 1.4;

/** What a screen reader gets for this whole scene: the stored text, then the fixed question as real MathML. */
function ScreenReaderText() {
  return (
    <div className="sr-only">
      <p>The file stores Question 16 in this order: {FILE_SAYS}</p>
      <p>
        After Read It Over: Which fraction is equivalent to <MathFrac n="4" d="4" />?
        {FOUND.slice(1).map((f) => (
          <span key={f.choice}> {f.choice}, <MathFrac n={f.n} d={f.d} />.</span>
        ))}
      </p>
    </div>
  );
}

/** The real Question 16. The camera goes into the printed page, the page drops away, and its marks slide past, huge,
 *  in the order the file stores them. Then the same marks swing home into fractions and the page comes back. */
export function QuestionScene() {
  const root = useRef<HTMLElement>(null);
  const film = useRef<Film | null>(null);
  const progress = useRef(0);
  const glow = useRef([0, 0, 0, 0, 0]);
  const glowing = useRef(-1);
  const paintRef = useRef<() => void>(() => {});
  const following = useRef(false);
  const [showing, setShowing] = useState<"file" | "fixed">("file");
  const [spoken, setSpoken] = useState(-1);
  const pinned = useWide(PIN_QUERY);

  const jumpEnds = useRef(0);

  /** Page scroll position for a moment of the film. */
  const yAt = useCallback((p: number) => {
    const el = root.current!;
    return el.getBoundingClientRect().top + window.scrollY + p * (el.offsetHeight - window.innerHeight);
  }, []);
  const jump = useCallback((to: "file" | "fixed") => {
    if (!film.current) return;
    jumpEnds.current = performance.now() + JUMP_S * 1000;
    scrollToY(yAt(to === "file" ? film.current.progressAtWord(AT_FILE_WORD) : AT_FIXED), JUMP_S);
  }, [yAt]);

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !pinned) return;
    const pin = el.querySelector<HTMLElement>(".qs-pin")!;
    const canvas = el.querySelector("canvas")!;
    const ctx = canvas.getContext("2d")!;
    const sheet = el.querySelector<HTMLElement>(".qs-sheet")!;
    const cover = el.querySelector<HTMLElement>(".qs-cover")!;
    const big = el.querySelector<HTMLElement>(".qs-big")!;
    const title = el.querySelector<HTMLElement>(".qs-title-file")!;
    const words = [...el.querySelectorAll<HTMLElement>(".qs-line span")];
    const owner = {};
    const tall = window.matchMedia("(max-aspect-ratio: 1/1)");
    let dpr = 1;
    let size = "";

    const paint = () => {
      const f = film.current;
      if (!f) return;
      const p = progress.current;
      const frame = f.draw(ctx, dpr, p, glow.current);
      sheet.style.transform = frame.sheet;
      sheet.style.visibility = frame.sheetShown ? "" : "hidden";
      cover.style.transform = `scaleY(${frame.wiped})`;
      big.style.transform = frame.bigWords;
      title.style.transform = `translate3d(${-frame.slid}px, 0, 0)`;
      words.forEach((w, i) => w.classList.toggle("is-said", i < frame.saidWords));
      pin.dataset.night = String(frame.night);
      pin.dataset.part = p < CUT.fall[1] ? "page" : p < CUT.gather[0] + 0.01 ? "file" : p < CUT.words[0] ? "home" : p < CUT.back[0] ? "one" : p < CUT.back[1] - 0.02 ? "back" : "fixed";
      setTone(owner, frame.night ? "night" : null);
      setShowing(p < CUT.rise[0] ? "file" : "fixed");
    };
    paintRef.current = paint;

    const fit = () => {
      dpr = Math.min(MAX_DPR, window.devicePixelRatio || 1);
      const w = pin.clientWidth, h = pin.clientHeight;
      // a phone's address bar hiding is a resize too, but the scene keeps its size
      const now = [w, h, dpr, tall.matches].join();
      if (now === size) return;
      size = now;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      const f = makeFilm(w, h, tall.matches);
      film.current = f;
      sheet.style.width = `${f.sheetW}px`;
      big.style.fontSize = `${f.bigWordsPx}px`;
      paint();
    };
    fit();
    window.addEventListener("resize", fit);
    const unscrub = scrubSection(el, SCRUB_LAG_S, (p) => { progress.current = p; paint(); });
    return () => {
      window.removeEventListener("resize", fit);
      unscrub();
      film.current = null;
      paintRef.current = () => {};
      setTone(owner, null);
    };
  }, [pinned]);

  // the spoken fraction swells, the last one settles back
  useEffect(() => {
    glowing.current = spoken;
    let frame = 0;
    const step = () => {
      let moving = false;
      glow.current = glow.current.map((g, i) => {
        const to = i === glowing.current ? 1 : 0;
        const next = Math.abs(to - g) < 0.01 ? to : g + (to - g) * GLOW_PER_FRAME;
        if (next !== to) moving = true;
        return clamp01(next);
      });
      paintRef.current();
      if (moving) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [spoken]);

  // while the file is read aloud the strip keeps up with the voice, until the visitor scrolls on their own
  useEffect(() => {
    const letGo = () => { following.current = false; };
    const onKey = (e: KeyboardEvent) => { if (/^(Arrow|Page|Home|End|Tab)/.test(e.key)) letGo(); };
    window.addEventListener("wheel", letGo, { passive: true });
    window.addEventListener("touchmove", letGo, { passive: true });
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("wheel", letGo);
      window.removeEventListener("touchmove", letGo);
      window.removeEventListener("keydown", onKey);
    };
  }, []);
  const onFileWord = useCallback((char: number | null) => {
    if (char === null) { following.current = false; return; }
    if (char === 0) following.current = true;
    if (!following.current || !film.current) return;
    getLenis()?.scrollTo(yAt(film.current.progressAtWord(fileWordAt(char))), { lerp: FOLLOW_LERP });
  }, [yAt]);
  const onFixedWord = useCallback((char: number | null) => setSpoken(char === null ? -1 : fixedGroupAt(char)), []);

  // tabbing on to something below while a jump is still gliding: let go, so the focused thing stays on screen
  useEffect(() => {
    const onFocusIn = (e: FocusEvent) => {
      if (performance.now() > jumpEnds.current || root.current?.contains(e.target as Node)) return;
      jumpEnds.current = 0;
      getLenis()?.scrollTo(window.scrollY, { immediate: true });
    };
    document.addEventListener("focusin", onFocusIn);
    return () => document.removeEventListener("focusin", onFocusIn);
  }, []);

  // with focus inside the scene, one key flips between the two halves
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== "c" || e.metaKey || e.ctrlKey || e.altKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
      if (!root.current?.contains(document.activeElement)) return;
      const box = root.current.getBoundingClientRect();
      if (!film.current || box.top > 50 || box.bottom < window.innerHeight - 50) return;
      jump(showing === "file" ? "fixed" : "file");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [jump, showing]);

  return (
    <section ref={root} className="qs" aria-labelledby="qs-title">
      <h2 id="qs-title" className="sr-only">What the file says, and what it should say</h2>
      <ScreenReaderText />

      {/* with motion: one full-screen scene, turned upright on a tall screen */}
      <div className="qs-pin qs-wide" data-part="page">
        <p className="qs-kicker" aria-hidden="true"><b>Question 16</b> New York&rsquo;s 2023 grade 3 math test, page 9</p>
        <div className="qs-sheet" aria-hidden="true" style={{ aspectRatio: `${PAGE_W} / ${PAGE_H}` }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/q16/page9.webp" alt="" width={2448} height={3168} loading="lazy" decoding="async" />
          <i className="qs-cover" />
          {CHOICES.map((c, i) => (
            <span key={c.words} className="qs-tag" data-on={spoken === i + 1} style={{ left: `${(c.x / PAGE_W) * 100}%`, top: `${(c.y / PAGE_H) * 100}%`, transitionDelay: `${i * 70}ms` }}>
              {c.words}
            </span>
          ))}
        </div>
        <canvas className="qs-canvas" aria-hidden="true" />
        <p className="qs-title-file" aria-hidden="true">This is what the file says.</p>
        <p className="qs-big" aria-hidden="true" data-on={spoken === 0}>
          <span className="qs-clip"><span>four</span></span>
          <span className="qs-clip"><span>fourths</span></span>
        </p>
        <p className="qs-line" aria-hidden="true">{FILE_WORDS.map((w, i) => <Fragment key={i}>{w === "?" && <i />}<span className={w === "?" ? "is-q" : ""}>{w}</span></Fragment>)}</p>
        <p className="qs-title-fixed" aria-hidden="true">
          {["This is", "what it", "should", "say."].map((l, i) => <span key={l} className="qs-clip"><span style={{ transitionDelay: `${i * 60}ms` }}>{l}</span></span>)}
        </p>
        <div className="qs-act qs-act-file">
          <PlayButton text={FILE_SAYS} label="Hear what the file says" tone="dark" testId="hear-file" onFocus={() => { if (root.current?.querySelector<HTMLElement>(".qs-pin")?.dataset.part !== "file") jump("file"); }} onWord={onFileWord} />
        </div>
        <div className="qs-act qs-act-fixed">
          <PlayButton text={FIXED_SAYS} label="Hear what it should say" tone="cobalt" testId="hear-fixed" onFocus={() => jump("fixed")} onWord={onFixedWord} />
        </div>
        <button type="button" className="qs-compare" data-showing={showing} onClick={() => jump(showing === "file" ? "fixed" : "file")}>
          <span>{showing === "file" ? "Show the fix" : "Show the file"}</span>
          <kbd aria-hidden="true">C</kbd>
        </button>
      </div>

      {/* reduced motion, and a phone on its side: the same two halves, one after the other */}
      <div className="qs-stack">
        <StoredRows />
        <FixedRows />
      </div>
    </section>
  );
}
