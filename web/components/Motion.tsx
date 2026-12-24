"use client";
import { useEffect, useLayoutEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { prefersReducedMotion } from "@/lib/motion/env";
import { setLenis } from "@/lib/motion/lenis";
import { loadMotion } from "@/lib/motion/load";
import { askForVoices } from "@/lib/voice";

export { getLenis } from "@/lib/motion/lenis";

/** Inline head script: on wide screens with motion allowed, mark the page "mw" so the CSS intro plays (home), or so the
 *  intro pieces wait for their script (/fix). A timer always removes it, so a failure never leaves a blank first screen. */
const HOME_INTRO_MS = 1950;
const OTHER_INTRO_MS = 2600;
export const INTRO_WAIT_SCRIPT =
  `try{var d=document.documentElement;if(matchMedia('(min-width:768px)').matches&&!matchMedia('(prefers-reduced-motion: reduce)').matches){d.classList.add('mw');setTimeout(function(){if(d.classList.contains('mw')){d.classList.remove('mw');dispatchEvent(new Event('rio:intro-done'))}},location.pathname==='/'?${HOME_INTRO_MS}:${OTHER_INTRO_MS})}}catch(e){}`;

const WIPE_MS = 700;
const LIGHT_FOLLOW_SECONDS = 0.9;
/** The header leaves when the page moves down and comes back when it moves up, so page text never runs under it. */
const HEAD_TOP_PX = 8;
const HEAD_STEP_PX = 6;

/** Site-wide motion: smooth scrolling on the GSAP ticker, a soft light under the mouse, a cobalt wipe on each new page,
 *  and the header that steps out of the way. GSAP and Lenis load after first paint. */
export function Motion() {
  const pathname = usePathname();
  const wipe = useRef<HTMLDivElement>(null);
  const light = useRef<HTMLDivElement>(null);
  const firstPath = useRef(pathname);
  const wentBack = useRef(false);

  useEffect(askForVoices, []);

  useEffect(() => {
    if (prefersReducedMotion()) return;
    let gone = false;
    let stop: (() => void) | null = null;
    Promise.all([loadMotion(), import("lenis")]).then(([{ gsap, ScrollTrigger }, { default: Lenis }]) => {
      if (gone) return;
      const lenis = new Lenis({ autoRaf: false, lerp: 0.11, anchors: true, stopInertiaOnNavigate: true });
      setLenis(lenis);
      lenis.on("scroll", ScrollTrigger.update);
      const tick = (time: number) => lenis.raf(time * 1000);
      gsap.ticker.add(tick);
      gsap.ticker.lagSmoothing(0);
      stop = () => { gsap.ticker.remove(tick); lenis.destroy(); setLenis(null); };
    }).catch(() => { /* plain browser scrolling is fine */ });
    return () => { gone = true; stop?.(); };
  }, []);

  useEffect(() => {
    const el = light.current;
    if (!el || prefersReducedMotion() || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    let gone = false;
    let stop: (() => void) | null = null;
    loadMotion().then(({ gsap }) => {
      if (gone) return;
      const x = gsap.quickTo(el, "x", { duration: LIGHT_FOLLOW_SECONDS, ease: "power3.out" });
      const y = gsap.quickTo(el, "y", { duration: LIGHT_FOLLOW_SECONDS, ease: "power3.out" });
      const move = (e: PointerEvent) => { el.classList.add("is-on"); x(e.clientX); y(e.clientY); };
      window.addEventListener("pointermove", move, { passive: true });
      stop = () => window.removeEventListener("pointermove", move);
    }).catch(() => {});
    return () => { gone = true; stop?.(); };
  }, []);

  useEffect(() => {
    const html = document.documentElement;
    let last = window.scrollY;
    let tall = html.scrollHeight;
    const onScroll = () => {
      const y = window.scrollY;
      // the page above the reader got longer or shorter and the browser held their place: nobody scrolled
      const held = html.scrollHeight !== tall && y >= HEAD_TOP_PX;
      tall = html.scrollHeight;
      if (held) { last = y; return; }
      if (y < HEAD_TOP_PX) { html.dataset.head = "top"; last = y; return; }
      if (Math.abs(y - last) < HEAD_STEP_PX) return;
      html.dataset.head = y > last ? "away" : "back";
      last = y;
    };
    // opened part-way down the page: show the header on its band, not bare over the text
    html.dataset.head = last < HEAD_TOP_PX ? "top" : "back";
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Back and Forward: the browser puts the reader where they were, so the new page must not jump to its top
  useEffect(() => {
    const onPop = () => { wentBack.current = window.location.pathname !== pathname; };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, [pathname]);

  useLayoutEffect(() => {
    const el = wipe.current;
    const keepPlace = wentBack.current;
    wentBack.current = false;
    if (!el || pathname === firstPath.current || prefersReducedMotion()) { firstPath.current = ""; return; }
    firstPath.current = "";
    if (!keepPlace) window.scrollTo(0, 0);
    el.style.visibility = "visible";
    const run = el.animate([{ clipPath: "inset(0% 0% 0% 0%)" }, { clipPath: "inset(0% 0% 100% 0%)" }], { duration: WIPE_MS, easing: "cubic-bezier(0.65, 0, 0.35, 1)", fill: "forwards" });
    run.onfinish = () => { el.style.visibility = "hidden"; };
    return () => { run.cancel(); el.style.visibility = "hidden"; };
  }, [pathname]);

  return (
    <>
      <div ref={light} className="cursor-light" aria-hidden="true" />
      <div ref={wipe} className="route-wipe" aria-hidden="true" />
    </>
  );
}
