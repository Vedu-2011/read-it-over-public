"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Reading } from "@/lib/types";
import type { TextItem } from "@/lib/webcopy";
import { kindOf, type MathNode } from "./explore";
import { boxOf, boxStyle, cropBox, drawPage, type PageInfo, type PdfDoc } from "./pages";
import { itemRect, type Mode, type Rect } from "./script";

export interface Drawing {
  bbox: Rect;
  kind: string;
}

export interface NowMark {
  /** the word being said, on this page */
  rect: Rect;
  mathId?: string;
  words?: string;
  mode: Mode;
}

export interface PageViewProps {
  pdf: PdfDoc;
  info: PageInfo;
  items: TextItem[];
  readings: Reading[];
  answers: Record<string, string>;
  drawings: Drawing[];
  pictureOnly: boolean;
  now: NowMark | null;
  explore: { id: string; rect: Rect; say: string } | null;
  cueId: string | null;
  reduced: boolean;
  onDrawn?: (n: number) => void;
  onMathKey: (r: Reading, e: React.KeyboardEvent<HTMLButtonElement>) => void;
  onMathPress: (r: Reading) => void;
  onMathBlur: (r: Reading) => void;
}

const MARK_SWEEP_MS = 1500; // the whole stored-order sweep, however many marks the page has
const MATH_PAD_PT = 4;

function mathLabel(r: Reading, answer?: string): string {
  if (r.status !== "ok" && !answer) return `Can't tell, page ${r.page}. I need your choice. Press Enter to choose.`;
  return `${kindOf(r.tree as MathNode)}: ${answer || r.speech}`;
}

export function PageView(p: PageViewProps) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [drawnWidth, setDrawnWidth] = useState(0);
  const [crops, setCrops] = useState<Record<string, string>>({});
  const { pdf, info, onDrawn } = p;

  // draw the page at the width it is shown, and again when that width changes
  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const ro = new ResizeObserver(([entry]) => {
      const w = Math.round(entry.contentRect.width);
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => setDrawnWidth((old) => (Math.abs(old - w) > 24 || !old ? w : old)), drawnWidth ? 180 : 0);
    });
    ro.observe(el);
    return () => {
      ro.disconnect();
      if (timer) clearTimeout(timer);
    };
  }, [drawnWidth]);

  useEffect(() => {
    const c = canvas.current;
    if (!c || !drawnWidth) return;
    let live = true;
    drawPage(pdf, info.n, c, drawnWidth)
      .then(() => live && onDrawn?.(info.n))
      .catch((err) => console.error("Could not draw page", info.n, err));
    return () => {
      live = false;
    };
  }, [pdf, info.n, drawnWidth, onDrawn]);

  // pictures of each expression's marks, so they can lift off the page while they are read
  const readingKey = p.readings.map((r) => r.id).join(",");
  useEffect(() => {
    const c = canvas.current;
    if (!c || !drawnWidth) return;
    let live = true;
    const run = () => {
      if (!live || !c.width) return;
      const out: Record<string, string> = {};
      for (const r of p.readings) {
        const src = cropBox(c, boxOf(info, r.bbox, MATH_PAD_PT));
        if (src) out[r.id] = src;
      }
      setCrops(out);
    };
    const t = setTimeout(run, 250);
    return () => {
      live = false;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readingKey, drawnWidth, info]);

  const marks = p.items.filter((it) => it.str.trim());
  const step = marks.length ? Math.min(22, MARK_SWEEP_MS / marks.length) : 0;
  const nowHere = p.now;

  return (
    <div
      ref={wrap}
      className="pl-page"
      style={{ aspectRatio: `${info.w} / ${info.h}` }}
      data-page={info.n}
      data-testid="page"
    >
      <canvas ref={canvas} className="pl-canvas" aria-hidden="true" />
      <div className="pl-overlay">
        {!p.reduced && (
          <div className="pl-marks" aria-hidden="true">
            {marks.map((it, k) => (
              <span key={k} className="pl-mark" style={{ ...boxStyle(boxOf(info, itemRect(it), 1)), animationDelay: `${Math.round(k * step)}ms` }} />
            ))}
          </div>
        )}

        {p.drawings.map((d, k) => (
          <div key={k} className="pl-drawing" style={boxStyle(boxOf(info, d.bbox, 6))} data-testid="drawing">
            <span className="pl-drawing-tag">A person needs to describe this {d.kind === "table" ? "table" : d.kind === "picture" ? "picture" : "drawing"}</span>
          </div>
        ))}

        {nowHere && !nowHere.mathId && <span className="pl-now" style={boxStyle(boxOf(info, nowHere.rect, 1.5))} aria-hidden="true" />}

        {p.readings.map((r, k) => {
          const answer = p.answers[r.id];
          const unsure = r.status !== "ok" && !answer;
          const isNow = nowHere?.mathId === r.id;
          const box = boxOf(info, r.bbox, MATH_PAD_PT);
          return (
            <button
              key={r.id}
              type="button"
              className="pl-math"
              data-unsure={unsure || undefined}
              data-now={isNow || undefined}
              data-mode={isNow ? nowHere?.mode : undefined}
              style={{ ...boxStyle(box), animationDelay: `${k * 90}ms` }}
              aria-label={mathLabel(r, answer)}
              aria-describedby="pl-math-hint"
              data-testid={unsure ? "math-unsure" : "math"}
              data-id={r.id}
              onClick={() => p.onMathPress(r)}
              onKeyDown={(e) => p.onMathKey(r, e)}
              onBlur={() => p.onMathBlur(r)}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {crops[r.id] && <img src={crops[r.id]} alt="" className="pl-math-img" draggable={false} />}
            </button>
          );
        })}

        {nowHere?.mathId && nowHere.words && (
          <Bubble info={info} rect={p.readings.find((r) => r.id === nowHere.mathId)?.bbox ?? nowHere.rect} mode={nowHere.mode} words={nowHere.words} />
        )}

        {p.explore && (
          <>
            <span className="pl-part" style={boxStyle(boxOf(info, p.explore.rect, 1.5))} aria-hidden="true" />
            <Bubble info={info} rect={p.readings.find((r) => r.id === p.explore?.id)?.bbox ?? p.explore.rect} mode="fixed" words={p.explore.say} explore />
          </>
        )}

        {p.cueId && !nowHere && !p.explore && (() => {
          const r = p.readings.find((x) => x.id === p.cueId);
          if (!r) return null;
          const b = boxOf(info, r.bbox, MATH_PAD_PT);
          return (
            <span className="pl-cue" style={{ left: `${b.left + b.width + 1.2}%`, top: `${b.top + b.height / 2}%` }} aria-hidden="true">
              Press to hear
            </span>
          );
        })()}

        {p.pictureOnly && (
          <div className="pl-picture" data-testid="picture-only">
            <p className="pl-picture-title">This page is a picture.</p>
            <p>I could not read it. A person needs to check this page.</p>
          </div>
        )}
      </div>
    </div>
  );
}

function Bubble({ info, rect, mode, words, explore }: { info: PageInfo; rect: Rect; mode: Mode; words: string; explore?: boolean }) {
  const b = boxOf(info, rect, MATH_PAD_PT);
  const right = b.left + b.width;
  const flip = right > 62; // near the right edge: put the words on the left
  const style: React.CSSProperties = flip
    ? { right: `${100 - b.left + 1.4}%`, top: `${b.top + b.height / 2}%` }
    : { left: `${right + 1.4}%`, top: `${b.top + b.height / 2}%` };
  return (
    <span className="pl-bubble" data-mode={mode} data-explore={explore || undefined} style={style} aria-hidden="true" key={words}>
      <span className="pl-bubble-tag">{explore ? "inside" : mode === "today" ? "the file says" : "fixed"}</span>
      <span className="pl-bubble-words">{words}</span>
    </span>
  );
}
