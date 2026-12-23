"use client";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { INTRO_DONE_EVENT, prefersReducedMotion } from "@/lib/motion/env";
import { fracState, type PartId } from "@/lib/motion/fracState";

const FractionScene = dynamic(
  // if the 3D file does not load, the still image simply stays
  () => import("@/components/three/FractionScene").then((m) => m.default, () => function NoScene() { return null; }),
  { ssr: false },
);

const SOFTWARE_3D = /swiftshader|llvmpipe|softpipe|software|basic render/i;

/** Only with a real graphics chip. A browser that draws 3D in software piles up frames, and leaving the page then waits
 *  for all of them (7 seconds or more), so there the still picture stays. */
function webglOk() {
  try {
    const c = document.createElement("canvas");
    const fast = { failIfMajorPerformanceCaveat: true };
    const gl = (c.getContext("webgl2", fast) || c.getContext("webgl", fast)) as WebGLRenderingContext | null;
    if (!gl) return false;
    // some browsers do not admit to it when asked, but the name of the renderer does
    const name = gl.getParameter(gl.getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
    return !SOFTWARE_3D.test(String(name));
  } catch {
    return false;
  }
}

/** The clay fraction. A still image of the same scene holds the spot (and stays on phones, no-WebGL and reduced
 *  motion); the live scene loads on wide screens after the intro, on idle. The parts of the still move with CSS. */
export function FractionStage({ split, live: allowLive }: { split: boolean; live: boolean }) {
  const [live, setLive] = useState(false);
  const [ready, setReady] = useState(false);
  const [seen, setSeen] = useState(true); // off the screen the scene rests
  const [shot, setShot] = useState<PartId | null>(null);
  const box = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!allowLive || prefersReducedMotion() || !window.matchMedia("(min-width: 768px)").matches || !webglOk()) return;
    const params = new URLSearchParams(location.search);
    if (params.has("still")) return;
    // ?shot=top|bar|bot|q renders one part alone, for scripts/hero-stills.mjs (makes the still images)
    const part = params.get("shot") as PartId | null;
    if (part && ["top", "bar", "bot", "q"].includes(part)) { queueMicrotask(() => { setShot(part); setLive(true); }); return; }
    let idle = 0;
    let usedIdle = false;
    const start = () => {
      const ric = (window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number }).requestIdleCallback;
      if (ric) { idle = ric(() => setLive(true), { timeout: 800 }); usedIdle = true; }
      else idle = window.setTimeout(() => setLive(true), 200);
    };
    if (!document.documentElement.classList.contains("mw")) start();
    else window.addEventListener(INTRO_DONE_EVENT, start, { once: true });
    return () => { window.removeEventListener(INTRO_DONE_EVENT, start); if (usedIdle) window.cancelIdleCallback?.(idle); else window.clearTimeout(idle); };
  }, [allowLive]);

  useEffect(() => {
    if (!live || !box.current) return;
    const io = new IntersectionObserver((es) => setSeen(es[es.length - 1].isIntersecting));
    io.observe(box.current);
    return () => io.disconnect();
  }, [live]);

  // lean toward the pointer (mouse only)
  useEffect(() => {
    if (!live || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    const move = (e: PointerEvent) => {
      const r = box.current?.getBoundingClientRect();
      if (!r) return;
      fracState.leanX = Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / (window.innerWidth / 2)));
      fracState.leanY = Math.max(-1, Math.min(1, (e.clientY - (r.top + r.height / 2)) / (window.innerHeight / 2)));
    };
    window.addEventListener("pointermove", move, { passive: true });
    return () => window.removeEventListener("pointermove", move);
  }, [live]);

  return (
    <span ref={box} className="frac-stage" data-split={split ? "true" : "false"} data-live={ready ? "true" : "false"}>
      <span className="frac-still" aria-hidden="true">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="part part-q" src="/hero/part-q.webp" alt="" width={720} height={720} decoding="async" />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="part part-top" src="/hero/part-top.webp" alt="" width={720} height={720} decoding="async" fetchPriority="high" />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="part part-bar" src="/hero/part-bar.webp" alt="" width={720} height={720} decoding="async" />
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="part part-bot" src="/hero/part-bot.webp" alt="" width={720} height={720} decoding="async" />
      </span>
      {live && (
        <span className="frac-live" aria-hidden="true">
          <FractionScene onReady={() => setReady(true)} only={shot ? [shot] : undefined} shot={!!shot} moving={seen} />
        </span>
      )}
    </span>
  );
}
