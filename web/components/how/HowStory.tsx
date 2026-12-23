"use client";
import { useEffect, useRef, useState } from "react";
import data from "@/data/how-story.json";

/* One real expression, read the way the engine reads it. Every number, box and word on this stage comes from
   web/data/how-story.json, which web/scripts/how-story.py writes by running the engine on the real file. */

type Box4 = [number, number, number, number];
interface Mark { i: number; ch: string; bbox: Box4; score: number | null; math: boolean }
interface TreeNode { t: string; v?: string; g?: number[]; c?: TreeNode[]; n?: TreeNode; d?: TreeNode }
interface Story {
  source: string;
  window: Box4;
  image: { src: string; w: number; h: number };
  marks: Mark[];
  bars: { k: number; bbox: Box4 }[];
  finderCut: number;
  expr: { glyphs: number[]; bbox: Box4; tree: TreeNode; speech: string; stored: string; pdfiumText: string };
  check: { good: { status: string; problems: string[] }; wrong: { status: string; problems: string[]; speech: string } };
  fixed: { alt: string; mcids: number[]; formulasOnPage: number; formulasInFile: number };
}

const S = data.story as unknown as Story;
const [WX0, , WX1, WY1] = S.window;
const VIEW_W = WX1 - WX0;
const VIEW_H = S.window[3] - S.window[1];
const SLOT_EM = 1.3;
const FRAC_LIFT_EM = 0.62;

type Beat = 0 | 1 | 2 | 3 | 4;
const BEATS: Beat[] = [0, 1, 2, 3, 4];
const CAPTIONS = ["What the file stores, in its order", "Finder score: how likely each mark is math", "Joined by the rules", "The checker: Can’t tell", "Inside the fixed PDF"];

const byI = new Map(S.marks.map((m) => [m.i, m]));
const exprMarks = [...S.expr.glyphs].sort((a, b) => a - b).map((i) => byI.get(i)!).filter(Boolean);
const storedSlot = new Map(exprMarks.map((m, k) => [m.i, k]));
const bar = S.bars[0];

interface Place { slot: number; lift: number }
/** Where each mark sits when the tree is read left to right: a fraction's top and bottom share one slot. */
function placesOf(tree: TreeNode, swap: boolean): { places: Map<number, Place>; barSlot: number } {
  const places = new Map<number, Place>();
  let barSlot = -1;
  (tree.c ?? []).forEach((node, slot) => {
    if (node.t === "frac" && node.n?.g && node.d?.g) {
      const [top, bottom] = swap ? [node.d, node.n] : [node.n, node.d];
      top.g!.forEach((i) => places.set(i, { slot, lift: -FRAC_LIFT_EM }));
      bottom.g!.forEach((i) => places.set(i, { slot, lift: FRAC_LIFT_EM }));
      barSlot = slot;
    } else node.g?.forEach((i) => places.set(i, { slot, lift: 0 }));
  });
  return { places, barSlot };
}
const RIGHT = placesOf(S.expr.tree, false);
const SWAPPED = placesOf(S.expr.tree, true);
const fracIds = new Set((S.expr.tree.c ?? []).filter((n) => n.t === "frac").flatMap((n) => [...(n.n?.g ?? []), ...(n.d?.g ?? [])]));

const two = (p: number | null) => (p == null ? "–" : p.toFixed(2));
const stripStored = exprMarks.map((m) => m.ch).join(" ");
const chromeText = S.expr.pdfiumText.replace(/\s+/g, " ").trim();
const wordX = S.marks.find((m) => m.ch === "x" && !m.math);
/** Rounded down, so "or more" stays true. */
const lowestInExpr = Math.floor(Math.min(...exprMarks.map((m) => m.score ?? 0)) * 100) / 100;
const [fixedFrom, fixedTo] = [S.fixed.mcids[0], S.fixed.mcids[S.fixed.mcids.length - 1]];

function rectOf(b: Box4) {
  return { x: b[0] - WX0, y: WY1 - b[3], width: b[2] - b[0], height: b[3] - b[1] };
}

function markFill(m: Mark, beat: Beat): { fill: string; opacity: number } {
  if (beat === 0) return m.math ? { fill: "var(--persimmon)", opacity: 0.34 } : { fill: "var(--persimmon)", opacity: 0 };
  if (beat === 1) return { fill: "var(--cobalt)", opacity: (m.score ?? 0) * 0.5 };
  if (beat === 3 && fracIds.has(m.i)) return { fill: "var(--persimmon)", opacity: 0.5 };
  return { fill: "var(--cobalt)", opacity: m.math ? (beat === 4 ? 0 : 0.32) : 0 };
}

function Stage({ beat }: { beat: Beat }) {
  const layout = beat === 3 ? SWAPPED : RIGHT;
  const ordered = beat >= 2;
  const exprRect = rectOf(S.expr.bbox);
  const pad = 2.2;
  return (
    <div className={`story-stage beat-${beat}`} aria-hidden="true">
      <div className="story-crop" style={{ aspectRatio: `${S.image.w} / ${S.image.h}` }}>
        <img src={S.image.src} width={S.image.w} height={S.image.h} alt="" loading="lazy" decoding="async" />
        <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} preserveAspectRatio="none">
          {S.marks.map((m) => {
            const r = rectOf(m.bbox);
            const f = markFill(m, beat);
            return <rect key={m.i} {...r} x={r.x - 0.4} width={r.width + 0.8} rx={1.2} fill={f.fill} fillOpacity={f.opacity} className="story-mark" />;
          })}
          {bar && <rect {...rectOf(bar.bbox)} y={rectOf(bar.bbox).y - 0.6} height={rectOf(bar.bbox).height + 1.2} rx={0.6} fill="var(--cobalt)" fillOpacity={beat === 2 ? 0.9 : 0} className="story-mark" />}
          <rect x={exprRect.x - pad} y={exprRect.y - pad} width={exprRect.width + 2 * pad} height={exprRect.height + 2 * pad} rx={3.5} fill="var(--cobalt)" fillOpacity={beat === 4 ? 0.16 : 0} stroke="var(--cobalt)" strokeWidth={1.4} strokeOpacity={beat === 4 ? 1 : 0} className="story-mark" />
        </svg>
      </div>

      <p className="story-cap">{CAPTIONS[beat]}</p>
      <div className="story-chips" style={{ width: `${(exprMarks.length - 1) * SLOT_EM + 1.2}em` }}>
        {exprMarks.map((m) => {
          const p = ordered ? layout.places.get(m.i) : { slot: storedSlot.get(m.i)!, lift: 0 };
          const slot = p?.slot ?? 0;
          const lift = p?.lift ?? 0;
          const bad = beat === 3 && fracIds.has(m.i);
          return (
            <span key={m.i} className={`story-chip${bad ? " is-bad" : ""}${beat >= 1 && (m.score ?? 0) >= S.finderCut ? " is-math" : ""}`} style={{ transform: `translate(${slot * SLOT_EM}em, ${lift}em)` }}>
              <span className="story-order">{(storedSlot.get(m.i) ?? 0) + 1}</span>
              {m.ch}
              <span className="story-score tnum">{two(m.score)}</span>
            </span>
          );
        })}
        <span className={`story-bar${beat === 3 ? " is-bad" : ""}`} style={{ transform: `translateX(${Math.max(layout.barSlot, 0) * SLOT_EM}em)` }} />
      </div>

      <div className="story-foot">
        {beat === 0 && (
          <p>
            PDFium, Chrome&rsquo;s PDF engine, copies it out as <q className="story-q">{chromeText}</q>
          </p>
        )}
        {beat === 1 && wordX && (
          <p>
            The x in &ldquo;x-intercept&rdquo; scores <b className="tnum">{two(wordX.score)}</b>. <b className="tnum">{S.finderCut}</b> or more counts as math.
          </p>
        )}
        {beat === 2 && <p className="story-say">&ldquo;{S.expr.speech}&rdquo;</p>}
        {beat === 3 && (
          <ul className="story-why">
            {S.check.wrong.problems.map((p) => (
              <li key={p}>{p.replace(/^layout_mismatch: /, "")}</li>
            ))}
          </ul>
        )}
        {beat === 4 && (
          <p className="story-tag">
            <span>Formula</span> Alt &ldquo;{S.fixed.alt}&rdquo;
          </p>
        )}
      </div>
    </div>
  );
}

const STEPS: { title: string; body: React.ReactNode }[] = [
  {
    title: "The file stores marks, not math.",
    body: (
      <>
        <p>
          This is choice A of Question 20. The file keeps it as {exprMarks.length} loose marks in the order they were drawn:{" "}
          <q className="story-q">{stripStored}</q>. The fraction&rsquo;s 9 and 5 come last.
        </p>
        <p>
          Copy it out with PDFium, the PDF engine inside Chrome, and you get <q className="story-q">{chromeText}</q>. The y and the x come out as nothing at all (more on that
          below).
        </p>
      </>
    ),
  },
  {
    title: "A small finder scores every mark.",
    body: (
      <p>
        A small trained network gives each mark a score from 0 to 1 for how likely it is to be math. It sees only characters, their places and
        sizes, never tags or font names. All {exprMarks.length} marks in choice A score {two(lowestInExpr)} or more. The x in &ldquo;x-intercept&rdquo;
        scores {two(wordX?.score ?? null)}, so it stays part of a word. Anything scoring {S.finderCut} or more counts as math. The points (9, 0) and (0, −5) in the
        question light up too, except the bracket that closes (9, 0).
      </p>
    ),
  },
  {
    title: "Rules join them by where they sit.",
    body: (
      <p>
        The 9 sits right above a short bar and the 5 right below it, so the rules make them a fraction. Then each piece is read left to right
        by its place on the page, not by the order it was stored. That gives &ldquo;{S.expr.speech}&rdquo;.
      </p>
    ),
  },
  {
    title: "The checker refuses a wrong one.",
    body: (
      <>
        <p>
          To test it, I swapped the top and bottom of the fraction, which would read &ldquo;{S.check.wrong.speech}&rdquo;.
          The checker works out where each piece should sit and measures where the marks really are. It found:
        </p>
        <ul className="how-list">
          {S.check.wrong.problems.map((p) => (
            <li key={p}>{p.replace(/^layout_mismatch: /, "")}</li>
          ))}
        </ul>
        <p>So it answers &ldquo;Can&rsquo;t tell&rdquo; and asks a person, instead of reading a wrong fraction out loud. The real tree passes every check.</p>
      </>
    ),
  },
  {
    title: "The words go into the same PDF.",
    body: (
      <p>
        The fixed file gets a Formula tag around these marks (marked content {fixedFrom} to {fixedTo}) holding the words &ldquo;{S.fixed.alt}&rdquo;.
        The page looks exactly the same. This page has {S.fixed.formulasOnPage} of these tags; the whole test has {S.fixed.formulasInFile}.
      </p>
    ),
  },
];

const WIDE_LINE = 0.55; // share of the screen height where a step becomes active when stage and text sit side by side
const PHONE_GAP = 40; // px under the stage on a phone

/** The scroll story: a stage that stays in view while five short steps scroll past it. */
export function HowStory() {
  const [beat, setBeat] = useState<Beat>(0);
  const steps = useRef<(HTMLLIElement | null)[]>([]);
  const pin = useRef<HTMLDivElement | null>(null);

  // The active step is the last one whose top has passed a reading line. On a phone the stage sits on top of the text, so
  // the line is just under the stage's real bottom; side by side (1024px and up) it is a little past the middle of the screen.
  useEffect(() => {
    const wide = window.matchMedia("(min-width: 1024px)");
    let frame = 0;
    const update = () => {
      frame = 0;
      const stage = pin.current;
      const line = wide.matches || !stage ? window.innerHeight * WIDE_LINE : stage.getBoundingClientRect().bottom + PHONE_GAP;
      let next: Beat = 0;
      for (const el of steps.current) if (el && el.getBoundingClientRect().top <= line) next = Number(el.dataset.beat) as Beat;
      setBeat(next);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div className="story">
      <div className="story-pin" ref={pin}>
        <Stage beat={beat} />
      </div>
      <ol className="story-steps">
        {BEATS.map((b) => (
          <li key={b} ref={(el) => { steps.current[b] = el; }} data-beat={b} className={`story-step${beat === b ? " is-on" : ""}`}>
            <h3 className="how-h3">
              <span className="story-n tnum" aria-hidden="true">{b + 1}</span> {STEPS[b].title}
            </h3>
            {STEPS[b].body}
          </li>
        ))}
      </ol>
    </div>
  );
}

export const STORY_SOURCE = S.source;
