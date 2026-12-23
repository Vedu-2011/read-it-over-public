"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { EASE, isWideScreen, prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";
import { getLenis } from "@/components/Motion";
import { FILE_SAYS, FIXED_SAYS } from "@/lib/hear";
import { CROP_W, FOUND, lineTargets } from "@/lib/q16-scene";
import { MathFrac } from "@/components/MathFrac";
import { PlayButton } from "./PlayButton";
import { Q16Page } from "./Q16Page";

/** Scroll position (share of the pinned scene) where each half is fully shown. Used by the compare key. */
const AT_FILE = 0.46;
const AT_FIXED = 0.88;
const SCROLL_LENGTH = "+=420%";
const FILE_WORDS = FILE_SAYS.split(" ");
/** The stem stays one piece; every mark after it is its own chip, in stored order. */
const STORED_PIECES = [FILE_WORDS.slice(0, 5).join(" "), ...FILE_WORDS.slice(5)];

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

/** Scroll one and two: the real Question 16, the marks in the order the file stores them, then put right. */
export function QuestionScene() {
  const root = useRef<HTMLElement>(null);
  const [showing, setShowing] = useState<"file" | "fixed">("file");
  const st = useRef<{ start: number; end: number } | null>(null);

  const jump = useCallback((to: "file" | "fixed") => {
    const s = st.current;
    if (!s) return;
    const y = s.start + (s.end - s.start) * (to === "file" ? AT_FILE : AT_FIXED);
    const lenis = getLenis();
    if (lenis) lenis.scrollTo(y, { duration: 1.2 });
    else window.scrollTo({ top: y });
  }, []);

  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || !isWideScreen()) return;
    const gsap = setupGsap();
    const ctx = gsap.context(() => {
      const page = el.querySelector<HTMLElement>(".qs-page")!;
      const targets = lineTargets();
      const marks = gsap.utils.toArray<HTMLElement>(".qs-page .q16-mark");
      const byOrder = [...marks].sort((a, b) => order(a) - order(b));
      function order(m: HTMLElement) {
        return ["stem", "q", "n4top", "n4bot", "A", "A2", "A1", "B", "B2", "B2b", "C", "C4", "C1", "D", "D4", "D2"].indexOf(m.dataset.mark!);
      }
      const unit = () => page.offsetWidth / CROP_W; // layout width: marks move inside the page's own (unscaled) space

      const tl = gsap.timeline({
        defaults: { ease: EASE.rise },
        scrollTrigger: {
          trigger: el,
          start: "top top",
          end: SCROLL_LENGTH,
          pin: ".qs-pin",
          scrub: 0.6,
          invalidateOnRefresh: true,
          onRefresh: (self) => { st.current = { start: self.start, end: self.end }; },
          onUpdate: (self) => {
            const p = self.progress;
            document.documentElement.classList.toggle("on-dark", p > 0.16 && p < 0.58);
            setShowing(p < 0.62 ? "file" : "fixed");
          },
          onLeave: () => document.documentElement.classList.remove("on-dark"),
          onLeaveBack: () => document.documentElement.classList.remove("on-dark"),
        },
      });
      // 0 → 0.12: the camera moves into the page until Question 16 fills the screen
      tl.fromTo(page, { scale: 0.56, yPercent: 8, rotate: -2.5 }, { scale: 1, yPercent: 0, rotate: 0, duration: 0.12 }, 0)
        .fromTo(".qs-kicker-in", { yPercent: 0 }, { yPercent: -120, duration: 0.06 }, 0.06)
        // 0.13 → 0.2: lights go down, the printed page falls away, the marks stay
        .to(".qs-pin", { backgroundColor: "#1d0f0a", duration: 0.07 }, 0.13)
        .to(".qs-page .q16-full, .qs-page .q16-blank", { opacity: 0, duration: 0.06 }, 0.15)
        .to(page, { boxShadow: "0 0 0 0 rgba(0,0,0,0)", backgroundColor: "rgba(255,255,255,0)", duration: 0.06 }, 0.15)
        .to(marks, { color: "#faf6ef", duration: 0.05 }, 0.14)
        .to(".qs-page [data-mark='q']", { color: "#ff5b2e", duration: 0.05 }, 0.16)
        .to(page, { scale: 1.12, yPercent: -10, duration: 0.12 }, 0.16)
        // 0.18 → 0.38: each mark lifts and takes its place in the order the file stores it
        .to(byOrder, {
          x: (_i: number, m: HTMLElement) => targets[m.dataset.mark!].dx * unit(),
          y: (_i: number, m: HTMLElement) => targets[m.dataset.mark!].dy * unit(),
          duration: 0.12,
          stagger: 0.008,
          ease: "power3.inOut",
        }, 0.19)
        .fromTo(".qs-h-file .qs-h-in", { yPercent: 110 }, { yPercent: 0, duration: 0.07, ease: EASE.out }, 0.4)
        .fromTo(".qs-play-file", { yPercent: 160 }, { yPercent: 0, duration: 0.06, ease: EASE.out }, 0.43)
        // 0.5 → 0.66: Read It Over passes over and every mark goes home
        .to(".qs-h-file .qs-h-in", { yPercent: -110, duration: 0.05 }, 0.5)
        .to(".qs-play-file", { yPercent: -160, duration: 0.05 }, 0.5)
        .fromTo(".qs-scan", { xPercent: -120 }, { xPercent: 1200, duration: 0.12, ease: "power2.inOut" }, 0.5)
        .to(byOrder, { x: 0, y: 0, duration: 0.11, stagger: 0.005, ease: "power3.inOut" }, 0.52)
        .to(".qs-pin", { backgroundColor: "#faf6ef", duration: 0.08 }, 0.55)
        .to(page, { x: () => window.innerWidth * 0.2, scale: 0.74, yPercent: -4, duration: 0.1 }, 0.56)
        .to(marks, { color: "#2b2522", duration: 0.06 }, 0.58)
        .to(page, { boxShadow: "0 30px 80px -30px rgba(120,50,20,.35)", backgroundColor: "rgba(255,255,255,1)", duration: 0.06 }, 0.58)
        .to(".qs-page .q16-blank", { opacity: 1, duration: 0.03 }, 0.69)
        .fromTo(".qs-page [data-label]", { scale: 0 }, { scale: 1, duration: 0.05, stagger: 0.012, ease: EASE.stamp }, 0.71)
        .fromTo(".qs-h-fixed .qs-h-in", { yPercent: 110 }, { yPercent: 0, duration: 0.07, ease: EASE.out }, 0.74)
        .fromTo(".qs-play-fixed", { yPercent: 160 }, { yPercent: 0, duration: 0.06, ease: EASE.out }, 0.77)
        .to({}, { duration: 0.14 }, 0.86);
    }, el);
    return () => {
      ctx.revert();
      document.documentElement.classList.remove("on-dark");
    };
  }, []);

  // one key flips between the two halves while the scene is on screen
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== "c" || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable]")) return;
      const s = st.current;
      if (!s || window.scrollY < s.start - 50 || window.scrollY > s.end + 50) return;
      jump(showing === "file" ? "fixed" : "file");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [jump, showing]);

  return (
    <section ref={root} className="qs" aria-labelledby="qs-title">
      <h2 id="qs-title" className="sr-only">What the file says, and what it should say</h2>
      <ScreenReaderText />

      {/* wide screens with motion: one pinned scene */}
      <div className="qs-pin qs-wide">
        <p className="qs-kicker" aria-hidden="true"><span className="qs-kicker-in">Question 16 · New York&rsquo;s 2023 grade 3 math test, page 9</span></p>
        <div className="qs-center">
          <Q16Page variant="sprites" labels className="qs-page" />
        </div>
        <div className="qs-scan" aria-hidden="true" />
        <div className="qs-copy">
          <div className="qs-hs">
            <p className="qs-h qs-h-file" aria-hidden="true"><span className="qs-h-in">This is what the file says.</span></p>
            <p className="qs-h qs-h-fixed" aria-hidden="true"><span className="qs-h-in">This is what it should say.</span></p>
          </div>
          <div className="qs-plays">
            <span className="qs-play-clip">
              <PlayButton text={FILE_SAYS} label="Hear what the file says" tone="dark" className="qs-play-file" testId="hear-file" onFocus={() => jump("file")} />
            </span>
            <span className="qs-play-clip">
              <PlayButton text={FIXED_SAYS} label="Hear what it should say" tone="cobalt" className="qs-play-fixed" testId="hear-fixed" onFocus={() => jump("fixed")} />
            </span>
          </div>
        </div>
        <button
          type="button"
          className="qs-compare"
          data-showing={showing}
          onClick={() => jump(showing === "file" ? "fixed" : "file")}
        >
          <span>{showing === "file" ? "Show the fix" : "Show the file"}</span>
          <kbd aria-hidden="true">C</kbd>
        </button>
      </div>

      {/* phones and reduced motion: the same two halves, one after the other */}
      <div className="qs-stack">
        <div className="qs-half qs-half-file">
          <p className="qs-kicker-s">Question 16 · New York&rsquo;s 2023 grade 3 math test, page 9</p>
          <Q16Page className="qs-s-page" />
          <p className="qs-order" aria-hidden="true">
            {STORED_PIECES.map((w, i) => (
              <span key={i} className={w === "?" ? "is-q" : ""}>{w}</span>
            ))}
          </p>
          <p className="qs-h-s" aria-hidden="true">This is what the file says.</p>
          <PlayButton text={FILE_SAYS} label="Hear what the file says" tone="dark" testId="hear-file" />
        </div>
        <div className="qs-half qs-half-fixed">
          <Q16Page labels className="qs-s-page" />
          <p className="qs-h-s" aria-hidden="true">This is what it should say.</p>
          <PlayButton text={FIXED_SAYS} label="Hear what it should say" tone="cobalt" testId="hear-fixed" />
        </div>
      </div>
    </section>
  );
}
