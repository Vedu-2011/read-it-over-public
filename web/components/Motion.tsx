"use client";
import { useEffect, useLayoutEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import Lenis from "lenis";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { EASE, prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";

/** Inline head script: on wide screens with motion allowed, hide the intro pieces until GSAP shows them.
 *  A 2.6 s safety timer removes the class, so a script failure never leaves a blank first screen. */
export const INTRO_WAIT_SCRIPT =
  "try{var d=document.documentElement;if(matchMedia('(min-width:768px)').matches&&!matchMedia('(prefers-reduced-motion: reduce)').matches){d.classList.add('mw');setTimeout(function(){d.classList.remove('mw')},2600)}}catch(e){}";

const WIPE_SECONDS = 0.7;
const LIGHT_FOLLOW_SECONDS = 0.9;

let lenisRef: Lenis | null = null;
/** The site's smooth scroller, if it is running (null with reduced motion). */
export function getLenis() {
  return lenisRef;
}

/** Site-wide motion: Lenis on the GSAP ticker, a soft light under the mouse, and a cobalt wipe on each new page. */
export function Motion() {
  const pathname = usePathname();
  const wipe = useRef<HTMLDivElement>(null);
  const light = useRef<HTMLDivElement>(null);
  const firstPath = useRef(pathname);

  useEffect(() => {
    if (prefersReducedMotion()) return;
    const gsap = setupGsap();
    const lenis = new Lenis({ autoRaf: false, lerp: 0.11, anchors: true });
    lenisRef = lenis;
    lenis.on("scroll", ScrollTrigger.update);
    const tick = (time: number) => lenis.raf(time * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(tick);
      lenis.destroy();
      lenisRef = null;
    };
  }, []);

  useEffect(() => {
    const el = light.current;
    if (!el || prefersReducedMotion() || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    const gsap = setupGsap();
    const x = gsap.quickTo(el, "x", { duration: LIGHT_FOLLOW_SECONDS, ease: "power3.out" });
    const y = gsap.quickTo(el, "y", { duration: LIGHT_FOLLOW_SECONDS, ease: "power3.out" });
    const move = (e: PointerEvent) => { el.classList.add("is-on"); x(e.clientX); y(e.clientY); };
    window.addEventListener("pointermove", move, { passive: true });
    return () => window.removeEventListener("pointermove", move);
  }, []);

  useLayoutEffect(() => {
    const el = wipe.current;
    if (!el || pathname === firstPath.current || prefersReducedMotion()) { firstPath.current = ""; return; }
    firstPath.current = "";
    const gsap = setupGsap();
    window.scrollTo(0, 0);
    const tween = gsap.fromTo(el, { clipPath: "inset(0% 0% 0% 0%)", visibility: "visible" },
      { clipPath: "inset(0% 0% 100% 0%)", duration: WIPE_SECONDS, ease: EASE.rise, onComplete: () => { gsap.set(el, { visibility: "hidden" }); } });
    return () => { tween.kill(); gsap.set(el, { visibility: "hidden" }); };
  }, [pathname]);

  return (
    <>
      <div ref={light} className="cursor-light" aria-hidden="true" />
      <div ref={wipe} className="route-wipe" aria-hidden="true" />
    </>
  );
}
