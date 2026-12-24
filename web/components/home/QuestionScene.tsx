"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { PIN_QUERY, useWide } from "@/lib/motion/useWide";
import { EASE, prefersReducedMotion } from "@/lib/motion/env";
import { scrubSection, withMotion } from "@/lib/motion/load";
import { useShortPhone } from "@/lib/motion/useShortPhone";
import { useTone } from "@/lib/motion/useTone";
import { FILE_SAYS, FIXED_SAYS } from "@/lib/hear";
import { fileWordAt, fixedGroupAt } from "@/lib/q16-order";
import { PlayButton } from "./PlayButton";
import { FilePanel, FixedPanel, SeenPanel } from "./Q16Rows";

/** Scrolling past this share of the scene shows the fix; scrolling back above it shows the file again. */
const FLIP_AT = 0.4;
const SCRUB_LAG_S = 0.2;
const HIDDEN = "inset(0% 100% 0% 0%)";
const SHOWN = "inset(0% 0% 0% 0%)";

/** The real Question 16 on one screen: the printed page on the left, what the PDF keeps on the right, row by row.
 *  A press or a scroll turns the right side into the fixed one in place. With reduced motion all three stand side by side. */
export function QuestionScene() {
  const root = useRef<HTMLElement>(null);
  const move = useRef<gsap.core.Timeline | null>(null);
  const isFixed = useRef(false);
  const speaking = useRef(false);
  const [fixed, setFixed] = useState(false);
  const [word, setWord] = useState<number | null>(null);
  const [group, setGroup] = useState(-1);
  const holds = useWide(PIN_QUERY);
  const short = useShortPhone();
  useTone(root, "flat");

  const show = useCallback((to: boolean) => {
    if (isFixed.current === to) return;
    isFixed.current = to;
    setFixed(to);
    if (to) move.current?.play();
    else move.current?.reverse();
  }, []);

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !holds) return;
    // one move: a blue band wipes across each row in turn. Without GSAP the same end state comes from the stylesheet.
    const unmove = withMotion(el, ({ gsap }) => {
      move.current = gsap.timeline({ paused: true, defaults: { ease: EASE.rise, duration: 0.7 } })
        .fromTo(".qp-fixed .qp-band", { clipPath: HIDDEN }, { clipPath: SHOWN, stagger: 0.09 }, 0)
        .fromTo(".qs-swap > :first-child", { y: 0, yPercent: 0 }, { yPercent: -110 }, 0.1)
        .fromTo(".qs-swap > :last-child", { y: 0, yPercent: 110 }, { yPercent: 0 }, 0.1);
      if (isFixed.current) move.current.progress(1);
      return () => { move.current = null; };
    });
    // on a short phone the scene does not hold still, so only the button changes it
    if (short) return unmove;
    let past = false;
    const unscrub = scrubSection(el, SCRUB_LAG_S, (p) => {
      if (p > FLIP_AT === past) return;
      past = !past;
      if (!speaking.current) show(past); // the picture stays with the voice until it is done
    });
    return () => { unmove(); unscrub(); };
  }, [holds, short, show]);

  // scrolled away above it: it starts with the broken file again next time
  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting && e.boundingClientRect.top > 0 && !speaking.current) show(false);
    }, { rootMargin: "0px 0px -5% 0px" }); // at the top of the page the scene still touches the screen's edge: that counts as away
    seen.observe(root.current!);
    return () => seen.disconnect();
  }, [show]);

  // with focus inside the scene, one key flips between before and after
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== "c" || e.metaKey || e.ctrlKey || e.altKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]")) return;
      if (root.current?.contains(document.activeElement)) show(!isFixed.current);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show]);

  const onFileWord = useCallback((char: number | null) => {
    speaking.current = char !== null;
    if (char === 0) show(false);
    setWord(char === null ? null : fileWordAt(char));
  }, [show]);
  const onFixedWord = useCallback((char: number | null) => {
    speaking.current = char !== null;
    if (char === 0) show(true);
    setGroup(char === null ? -1 : fixedGroupAt(char));
  }, [show]);

  return (
    <section ref={root} className="qs" data-short={short} aria-labelledby="qs-title">
      <div className="qs-pin" data-part={fixed ? "fixed" : "file"}>
        <h2 id="qs-title" className="qs-title">
          <span>The page looks fine.</span>{" "}
          <span>The text inside is <span className="qs-swap"><span>broken.</span><span aria-hidden="true">fixed.</span></span></span>
        </h2>
        <div className="qs-panels">
          <SeenPanel />
          <FilePanel now={word} />
          <FixedPanel lit={group} />
        </div>
        <div className="qs-do">
          <button type="button" className="qs-fix" data-testid="show-fix" onClick={() => show(!fixed)}>
            <span>{fixed ? "Show it broken" : "Show the fix"}</span>
            <kbd aria-hidden="true">C</kbd>
          </button>
          <PlayButton text={FILE_SAYS} label="Hear it before" tone="light" testId="hear-file" onWord={onFileWord} />
          <PlayButton text={FIXED_SAYS} label="Hear it after" tone="cobalt" testId="hear-fixed" onWord={onFixedWord} />
          <p className="qs-why">Read It Over puts the fractions back into the PDF, as words.</p>
        </div>
      </div>
    </section>
  );
}
