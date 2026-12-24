"use client";
import { Fragment, memo, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { Reading } from "@/lib/types";
import type { TextItem } from "@/lib/webcopy";
import { kindOf, type MathNode } from "./explore";
import { CAMERA_REST, type Camera, MIN_TAP_PX, boxOf, boxStyle, cameraOn, clearest, cropBox, drawingTags, inkIn, nearestTap, spreadTaps, tapStyle, drawPage, type Box, type PageInfo, type PdfDoc } from "./pages";
import { itemRect, type Mode, type Rect } from "./script";
import { AddBox } from "./AddBox";
import type { Spot } from "./add";
import { besideMath, clearBeside, placeStyle, textPx, viewOf, wordsBox, type View } from "./beside";

export interface Drawing {
  bbox: Rect;
  kind: string;
}

export interface NowMark {
  /** the word being said, on this page */
  rect: Rect;
  /** my own words about the page, not a word printed on it: nothing to light up */
  note?: boolean;
  mathId?: string;
  words?: string;
  /** a "Can't tell" nobody has answered: the words are the file's own, and I say so */
  unsure?: boolean;
  mode: Mode;
}

/** waiting = the reader has not reached this page; failed = it stopped here; blank = nothing is printed on it */
export type PageState = "waiting" | "read" | "picture" | "failed" | "blank";

export interface PageViewProps {
  state: PageState;
  /** the file has more than one page, so each page wears its number */
  numbered: boolean;
  pdf: PdfDoc;
  info: PageInfo;
  /** the line being read on this page, while the voice plays: the page camera follows it */
  focus: Rect | null;
  items: TextItem[];
  readings: Reading[];
  answers: Record<string, string>;
  drawings: Drawing[];
  now: NowMark | null;
  explore: { id: string; rect: Rect; say: string } | null;
  cueId: string | null;
  /** while playing: what each piece of math says in the current mode, by reading id */
  tags: Record<string, string> | null;
  tagMode: Mode;
  reduced: boolean;
  /** the teacher is pointing at math I missed, on any page; `spot` = the box, when it is on this one */
  adding: boolean;
  spot: Spot | null;
  onAdd: (page: number) => void;
  onSpot: (page: number, spot: Spot) => void;
  onSpotDone: () => void;
  onMathKey: (r: Reading, e: React.KeyboardEvent<HTMLButtonElement>) => void;
  onMathPress: (r: Reading) => void;
  onMathBlur: (r: Reading) => void;
}

const PHONE_QUERY = "(max-width: 699px)";
const CROP_PAD_PT = 6;
/** Crop only when the margins are worth taking away (the content uses less than this share of the page width). */
const CROP_MIN_GAIN = 0.92;

function subscribePhone(cb: () => void) {
  const mq = window.matchMedia(PHONE_QUERY);
  mq.addEventListener("change", cb);
  return () => mq.removeEventListener("change", cb);
}
const isPhone = () => window.matchMedia(PHONE_QUERY).matches;

/** Running headers and footers ("GO ON", "Page 8", "Session 1") sit in these bands. Short words there do not get to set
 *  the crop; a real sentence in the band still does, so no content is ever cut away. */
const FURNITURE_TOP_PCT = 9;
const FURNITURE_BOTTOM_PCT = 84;
const FURNITURE_MAX_CHARS = 12;

/** The part of the page that has anything on it, as a Box. Empty margins are cut away so the print is as big as it can be. */
export function contentBox(info: PageInfo, items: TextItem[], readings: Reading[], drawings: Drawing[]): Box | null {
  const middle = (b: Box) => b.top + b.height / 2;
  const textBoxes = items
    .filter((it) => it.str.trim())
    .map((it) => ({ b: boxOf(info, itemRect(it), CROP_PAD_PT), short: it.str.trim().length <= FURNITURE_MAX_CHARS }))
    .filter(({ b, short }) => !short || (middle(b) > FURNITURE_TOP_PCT && middle(b) < FURNITURE_BOTTOM_PCT))
    .map(({ b }) => b);
  const boxes = [
    ...textBoxes,
    ...readings.map((r) => boxOf(info, r.bbox as Rect, CROP_PAD_PT)),
    ...drawings.map((d) => boxOf(info, d.bbox, CROP_PAD_PT)),
  ];
  if (!boxes.length) return null;
  const left = Math.max(0, Math.min(...boxes.map((b) => b.left)));
  const top = Math.max(0, Math.min(...boxes.map((b) => b.top)));
  const right = Math.min(100, Math.max(...boxes.map((b) => b.left + b.width)));
  const bottom = Math.min(100, Math.max(...boxes.map((b) => b.top + b.height)));
  if (right - left < 1 || bottom - top < 1) return null;
  if ((right - left) / 100 > CROP_MIN_GAIN && (bottom - top) / 100 > CROP_MIN_GAIN) return null;
  return { left, top, width: right - left, height: bottom - top };
}

const CAMERA_STEP = 0.1;
const FULL_FRAME: Box = { left: 0, top: 0, width: 100, height: 100 };

/** The biggest zoom on the line being read that still shows every printed word in view whole: nothing is ever cut at
 *  the frame edge. Short lines (answer choices, a number pattern) get close; a long question line stays at full width. */
function safeCamera(f: Box, words: Box[], crop: Box | null, maxScale: number): Camera {
  const c = crop ?? FULL_FRAME;
  const inFrame = words.map((b) => {
    const left = ((b.left - c.left) / c.width) * 100;
    const top = ((b.top - c.top) / c.height) * 100;
    return { left, top, right: left + (b.width / c.width) * 100, bottom: top + (b.height / c.height) * 100 };
  });
  for (let s = maxScale; s > 1 + CAMERA_STEP / 2; s -= CAMERA_STEP) {
    const cam = cameraOn(f, crop, s);
    const [x0, x1] = [-cam.x / cam.s, (100 - cam.x) / cam.s];
    const [y0, y1] = [-cam.y / cam.s, (100 - cam.y) / cam.s];
    const whole = inFrame.every((w) => w.bottom <= y0 || w.top >= y1 || (w.left >= x0 - 0.5 && w.right <= x1 + 0.5));
    if (whole) return cam;
  }
  return CAMERA_REST;
}

/** How far the camera may zoom in on the line being read. */
const CAMERA_MAX_PHONE = 2.4;
const CAMERA_MAX_WIDE = 1.6;

const MARK_SWEEP_MS = 1500; // the whole stored-order sweep, however many marks the page has
const MATH_PAD_PT = 2.5;

function mathLabel(r: Reading, answer?: string): string {
  if (r.status !== "ok" && !answer) return `Can't tell, page ${r.page}. I need your choice. Press Enter to choose.`;
  if (r.status !== "ok") return `Math: ${answer}`; // the teacher's words, not my shape of it
  return `${kindOf(r.tree as MathNode)}: ${r.speech}`;
}

/** How far outside the screen a page starts to be drawn. Pages further away hold no pixels, so 60 pages stay light. */
const DRAW_AHEAD = "1200px 0px";

/** How big the "Check by hand" tag on a drawing is, on a page this wide (its type grows with the page). */
const tagSize = (pageWidth: number) => {
  const type = Math.max(12, pageWidth * 0.017);
  return { width: type * 9, height: type * 1.65 + 4 };
};

const LABEL_NOTE: Record<PageState, string> = { waiting: ", not read yet", read: "", picture: "", failed: "", blank: ", nothing on it" };

export const PageView = memo(function PageView(p: PageViewProps) {
  const wrap = useRef<HTMLDivElement>(null);
  const leaf = useRef<HTMLDivElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [drawnWidth, setDrawnWidth] = useState(0);
  const [crops, setCrops] = useState<Record<string, string>>({});
  /** which of its spots each drawing's tag takes, once the page is drawn and I can see where the print is */
  const [tagSpots, setTagSpots] = useState<number[]>([]);
  // bumps each time a draw of this page lands on the canvas, so math pictures are cut from real pixels
  const [drawnVersion, setDrawnVersion] = useState(0);
  const [near, setNear] = useState(false);
  const { pdf, info, reduced } = p;
  const phone = useSyncExternalStore(subscribePhone, isPhone, () => false);
  const itemCount = p.items.length;
  const readingIds = p.readings.map((r) => r.id).join(",");
  const drawingCount = p.drawings.length;
  // a page I can't read is shown whole, so nothing on it is cut away unseen
  const whole = p.state === "picture" || p.state === "failed" || p.adding;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const crop = useMemo(() => (whole ? null : contentBox(info, p.items, p.readings, p.drawings)), [whole, info, itemCount, readingIds, drawingCount]);

  // draw the page at the width it is shown, and again when that width changes
  useLayoutEffect(() => {
    const el = sheet.current;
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
    const el = wrap.current;
    if (!el) return;
    const io = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), { rootMargin: DRAW_AHEAD });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // extra pixels only where the camera may zoom: a one-page file, or the page being read
  const zoomed = !reduced && (!p.numbered || !!p.focus);
  useEffect(() => {
    const c = canvas.current;
    if (!c || !drawnWidth || !near) return;
    const off = new AbortController();
    drawPage(pdf, info.n, c, drawnWidth, zoomed ? (phone ? CAMERA_MAX_PHONE : CAMERA_MAX_WIDE) : 1, off.signal)
      .then((drawn) => drawn && setDrawnVersion((v) => v + 1))
      .catch((err) => !off.signal.aborted && console.error("Could not draw page", info.n, err));
    return () => off.abort();
  }, [pdf, info.n, drawnWidth, zoomed, phone, near]);

  // far from the screen: give the pixels back
  useEffect(() => {
    const c = canvas.current;
    if (near || !c) return;
    c.width = c.height = 0;
  }, [near]);

  // pictures of each expression's marks, so they can lift off the page while they are read
  useEffect(() => {
    const c = canvas.current;
    if (!c || !drawnVersion || !near) return;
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
    const t = setTimeout(run, 0);
    return () => {
      live = false;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readingIds, drawnVersion, info, near]);

  const sheetH = (drawnWidth * info.h) / info.w;
  const mathBoxes = useMemo(() => p.readings.map((r) => boxOf(info, r.bbox, MATH_PAD_PT)), [p.readings, info]);
  const { nudges, crowded } = useMemo(
    () => (drawnWidth ? spreadTaps(mathBoxes, drawnWidth, sheetH, crop ?? FULL_FRAME) : { nudges: [], crowded: false }),
    [mathBoxes, drawnWidth, sheetH, crop],
  );
  const drawn = useMemo(() => {
    const boxes = p.drawings.map((d) => boxOf(info, d.bbox, 6));
    const size = tagSize(drawnWidth);
    const tags = drawnWidth ? drawingTags(boxes, { width: (size.width / drawnWidth) * 100, height: (size.height / sheetH) * 100 }, crop ?? FULL_FRAME) : [];
    return p.drawings.map((_, k) => ({ box: boxes[k], tag: tags[k] }));
  }, [p.drawings, info, drawnWidth, sheetH, crop]);
  useEffect(() => {
    const c = canvas.current;
    if (!c || !drawnVersion || !near || !c.width || !drawn.length) return;
    const t = setTimeout(() => c.width && setTagSpots(drawn.map(({ tag }) => (tag?.spots.length ? clearest(tag.spots.map((s) => inkIn(c, s))) : 0))), 0);
    return () => clearTimeout(t);
  }, [drawn, drawnVersion, near]);
  /** Crowded page: the marks are too close for a finger, so the big buttons sit under the page. */
  const onPaperTap = (e: React.MouseEvent<HTMLDivElement>) => {
    const at = e.currentTarget.getBoundingClientRect();
    const k = nearestTap(mathBoxes, ((e.clientX - at.left) / at.width) * 100, ((e.clientY - at.top) / at.height) * 100, at.width, at.height);
    if (k >= 0) p.onMathPress(p.readings[k]);
  };
  // the buttons move from the page to under it (or back) when the page is resized: keep the keyboard on the same math
  const lastFocus = useRef("");
  // the keyboard is on math of this page: the camera rests, so that math is never outside the zoomed view
  const [keyboardHere, setKeyboardHere] = useState(false);
  useLayoutEffect(() => {
    if (!lastFocus.current || document.activeElement !== document.body) return;
    leaf.current?.querySelector<HTMLElement>(`button[data-id="${lastFocus.current}"]`)?.focus({ preventScroll: true });
  }, [crowded]);
  const mathButton = (r: Reading, look: { className: string; style?: React.CSSProperties }, inside?: React.ReactNode) => {
    const unsure = r.status !== "ok" && !p.answers[r.id];
    return (
      <button
        type="button"
        {...look}
        data-now={p.now?.mathId === r.id || undefined}
        data-unsure={unsure || undefined}
        aria-label={mathLabel(r, p.answers[r.id])}
        aria-describedby="pl-math-hint"
        data-testid={unsure ? "math-unsure" : "math"}
        data-id={r.id}
        onClick={() => p.onMathPress(r)}
        onKeyDown={(e) => p.onMathKey(r, e)}
        onFocus={(e) => {
          lastFocus.current = r.id;
          setKeyboardHere(e.currentTarget.matches(":focus-visible"));
        }}
        onBlur={(e) => {
          setKeyboardHere(false);
          if (e.relatedTarget) lastFocus.current = "";
          p.onMathBlur(r);
        }}
      >
        {inside}
      </button>
    );
  };

  const marks = useMemo(() => p.items.filter((it) => it.str.trim()), [p.items]);
  const step = marks.length ? Math.min(22, MARK_SWEEP_MS / marks.length) : 0;
  const nowHere = p.now;
  const canPoint = p.state !== "waiting" && p.state !== "blank";
  const focused = !!p.focus && !reduced;
  const wordBoxes = useMemo(() => (focused ? marks.map((it) => boxOf(info, itemRect(it), 1)) : []), [focused, marks, info]);
  const cam = p.focus && focused && !keyboardHere ? safeCamera(boxOf(info, p.focus, 6), wordBoxes, crop, phone ? CAMERA_MAX_PHONE : CAMERA_MAX_WIDE) : CAMERA_REST;
  // the words beside the math measure themselves against what the frame shows right now, so none is cut at its edge
  const view = viewOf(crop, cam);
  const pageW = (drawnWidth * (crop ?? FULL_FRAME).width) / 100;
  /** everything printed here, so the words beside the math never lie over any of it */
  const print = useMemo(() => [...marks.map((it) => boxOf(info, itemRect(it), 0)), ...drawn.map((d) => d.box)], [marks, info, drawn]);

  /** where each piece's words go; each keeps off the print and off the words already placed */
  const tagSpotsHere: Record<string, ReturnType<typeof clearBeside>> = {};
  if (p.tags && drawnWidth) {
    const taken = [...print];
    const height = tagHeight(pageW, sheetH);
    p.readings.forEach((r, k) => {
      const words = p.tags?.[r.id];
      if (!words) return;
      const width = tagWidth(words, p.tagMode, pageW, drawnWidth);
      const spot = (tagSpotsHere[r.id] = clearBeside(mathBoxes[k], [{ width, height }], taken, view, TAG_GAP_PCT));
      if (spot) taken.push(wordsBox(spot.place, mathBoxes[k], width, height));
    });
  }

  return (
    <div ref={leaf} className="pl-leaf" data-leaf={info.n} data-state={p.state} role={p.numbered ? "group" : undefined} aria-label={p.numbered ? `Page ${info.n}` : undefined}>
    {p.numbered && (
      <p id={`pl-page-${info.n}`} tabIndex={-1} className="pl-leaf-label" data-testid="page-label">
        Page {info.n}
        {LABEL_NOTE[p.state]}
      </p>
    )}
    {p.state === "picture" && (
      <div className="pl-picture" data-testid="picture-only">
        <p className="pl-picture-title">This page is a picture.</p>
        <p>I could not read it. Check this page by hand.</p>
      </div>
    )}
    {p.state === "failed" && (
      <div className="pl-picture" data-testid="page-failed">
        <p className="pl-picture-title">I could not read this page.</p>
        <p>Nothing on it was changed. Check this page by hand.</p>
      </div>
    )}
    <div
      ref={wrap}
      className="pl-page"
      style={{ aspectRatio: crop ? `${info.w * crop.width} / ${info.h * crop.height}` : `${info.w} / ${info.h}` }}
      data-page={info.n}
      data-cropped={crop ? true : undefined}
      data-testid="page"
    >
      <div
        className="pl-cam"
        data-on={cam.s > 1 || undefined}
        style={{ transform: cam.s > 1 ? `translate(${cam.x}%, ${cam.y}%) scale(${cam.s})` : undefined }}
      >
      <div ref={sheet} className="pl-sheet" style={crop ? sheetStyle(crop) : undefined}>
      <canvas ref={canvas} className="pl-canvas" aria-hidden="true" />
      <div className="pl-overlay" onClick={crowded ? onPaperTap : undefined} data-crowded={crowded || undefined}>
        {!reduced && info.n === 1 && (
          <div className="pl-marks" aria-hidden="true">
            {marks.map((it, k) => (
              <span key={k} className="pl-mark" style={{ ...boxStyle(boxOf(info, itemRect(it), 1)), animationDelay: `${Math.round(k * step)}ms` }} />
            ))}
          </div>
        )}

        {drawn.map(({ box }, k) => (
          <div key={k} className="pl-drawing" style={boxStyle(box)} data-testid="drawing" />
        ))}
        {drawn.map(({ tag }, k) => {
          if (!tag?.count) return null;
          const at = tag.spots[tagSpots[k] ?? 0] ?? tag.spots[0];
          return (
            <span key={k} className="pl-drawing-tag" style={{ top: `${at.top}%`, ...(at.end ? { right: `${100 - at.left - at.width}%` } : { left: `${at.left}%` }) }} data-testid="drawing-tag">
              Check by hand
            </span>
          );
        })}

        {nowHere && !nowHere.mathId && !nowHere.note && <span className="pl-now" style={boxStyle(boxOf(info, nowHere.rect, 1.5))} aria-hidden="true" />}

        {p.readings.map((r, k) => {
          const answer = p.answers[r.id];
          const unsure = r.status !== "ok" && !answer;
          const isNow = nowHere?.mathId === r.id;
          const box = mathBoxes[k];
          return (
            <Fragment key={r.id}>
              {/* the tap area: at least 24 px and never on top of its neighbour. The box you see is the next element. */}
              {!crowded && mathButton(r, { className: "pl-math", style: tapStyle(box, MIN_TAP_PX, nudges[k]) })}
              <span
                className="pl-math-box"
                data-box={r.id}
                data-unsure={unsure || undefined}
                data-now={isNow || undefined}
                data-mode={isNow ? nowHere?.mode : undefined}
                style={{ ...boxStyle(box), animationDelay: `${k * 90}ms` }}
                aria-hidden="true"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                {near && crops[r.id] && <img src={crops[r.id]} alt="" className="pl-math-img" draggable={false} />}
              </span>
            </Fragment>
          );
        })}

        {/* never words on a blank page: they come with the print */}
        {p.tags && drawnVersion > 0 &&
          p.readings.map((r) => {
            const words = p.tags?.[r.id];
            if (!words || nowHere?.mathId === r.id) return null;
            const b = boxOf(info, r.bbox, MATH_PAD_PT);
            const spot = tagSpotsHere[r.id];
            if (drawnWidth && !spot) return null;
            const at = spot?.place;
            return (
              <span
                key={`tag-${r.id}`}
                className="pl-tag"
                data-mode={p.tagMode}
                data-side={at?.side}
                data-unsure={(p.tagMode === "fixed" && r.status !== "ok" && !p.answers[r.id]) || undefined}
                style={at ? placeStyle(at, b) : { left: `${b.left + b.width + TAG_GAP_PCT}%`, top: `${b.top + b.height / 2}%` }}
                aria-hidden="true"
                data-testid="math-tag"
              >
                {words}
              </span>
            );
        })}

        {nowHere?.mathId && nowHere.words && (
          <Bubble info={info} rect={p.readings.find((r) => r.id === nowHere.mathId)?.bbox ?? nowHere.rect} mode={nowHere.mode} words={nowHere.words} unsure={nowHere.unsure} print={print} view={view} pageW={pageW} sheetW={drawnWidth} sheetH={sheetH} />
        )}

        {p.explore && (
          <>
            <span className="pl-part" style={boxStyle(boxOf(info, p.explore.rect, 1.5))} aria-hidden="true" />
            <Bubble info={info} rect={p.readings.find((r) => r.id === p.explore?.id)?.bbox ?? p.explore.rect} mode="fixed" words={p.explore.say} explore view={view} pageW={pageW} sheetW={drawnWidth} sheetH={sheetH} />
          </>
        )}

        {p.cueId && !nowHere && !p.explore && (() => {
          const r = p.readings.find((x) => x.id === p.cueId);
          if (!r) return null;
          const b = boxOf(info, r.bbox, MATH_PAD_PT);
          const size = { width: tagWidth(CUE_WORDS, "today", pageW, drawnWidth), height: tagHeight(pageW, sheetH) * CUE_TALL };
          const spot = drawnWidth ? clearBeside(b, [size], print, view, TAG_GAP_PCT) : null;
          if (!spot) return null; // no clear paper near it: the side of the page says it too
          return (
            <span className="pl-cue" data-side={spot.place.side} style={placeStyle(spot.place, b)} aria-hidden="true">
              {CUE_WORDS}
            </span>
          );
        })()}
        {p.adding && canPoint && <AddBox info={info} spot={p.spot} onSpot={p.onSpot} onDone={p.onSpotDone} />}
      </div>
      </div>
      </div>
    </div>
    {canPoint && !p.adding && (
      <button type="button" id={`pl-add-page-${info.n}`} className="pl-btn-quiet pl-add-page" onClick={() => p.onAdd(info.n)} data-testid="add-open-page">
        Add math it missed{p.numbered && <span className="sr-only"> on page {info.n}</span>}
      </button>
    )}
    {crowded && (
      <div className="pl-taps" data-testid="crowded-math">
        <p>The math on this page is printed close together. Tap it here.</p>
        <ul>
          {p.readings.map((r) => (
            <li key={r.id}>
              {mathButton(
                r,
                { className: "pl-tap" },
                // the same size before and after the picture is ready, so nothing below it jumps
                <span className="pl-tap-marks" style={tapMarksStyle(r)}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {crops[r.id] && <img src={crops[r.id]} alt="" draggable={false} />}
                </span>,
              )}
            </li>
          ))}
        </ul>
      </div>
    )}
    </div>
  );
});

const CUE_WORDS = "Press to hear";
/** The cue has more paper around its words than a tag has. */
const CUE_TALL = 1.35;
const TAP_MARKS_PX = 26;
/** One line of marks at reading size; a very wide formula shrinks to fit the screen. */
function tapMarksStyle(r: Reading): React.CSSProperties {
  const ratio = (r.bbox[2] - r.bbox[0] + 2 * MATH_PAD_PT) / (r.bbox[3] - r.bbox[1] + 2 * MATH_PAD_PT);
  return { aspectRatio: ratio, width: `min(${Math.round(TAP_MARKS_PX * ratio)}px, 100%)` };
}

/** Places the full page so only the cropped part shows through the frame. */
function sheetStyle(c: Box): React.CSSProperties {
  return {
    width: `${(100 / c.width) * 100}%`,
    height: `${(100 / c.height) * 100}%`,
    left: `${(-c.left / c.width) * 100}%`,
    top: `${(-c.top / c.height) * 100}%`,
  };
}

interface BubbleProps {
  info: PageInfo;
  rect: Rect;
  mode: Mode;
  words: string;
  explore?: boolean;
  unsure?: boolean;
  /** while the page plays: everything printed on it. The words step back rather than cover a row; the caption has them all. */
  print?: Box[];
  /** what the frame shows of the sheet, and the page and sheet widths in px, so the bubble stays whole inside the frame */
  view: View;
  pageW: number;
  sheetW: number;
  sheetH: number;
}

/** The type in a tag and a bubble grows with the page (player.css: max(13px, 2.3cqw) and max(14px, 2.7cqw)). */
const TAG_TYPE = { min: 13, cqw: 0.023 };
const BUBBLE_TYPE = { min: 14, cqw: 0.027, maxCqw: 0.46 };
const TAG_GAP_PCT = 2.4;
const BUBBLE_GAP_PCT = 1.4;

/** A tag's width in % of the sheet: its words, the "says " in front of them today, and its padding (0.5em a side). */
function tagWidth(words: string, mode: Mode, pageW: number, sheetW: number): number {
  const px = Math.max(TAG_TYPE.min, pageW * TAG_TYPE.cqw);
  const says = mode === "today" ? textPx("says ", px, 500) : 0;
  return ((says + textPx(words, px, 600) + px) / sheetW) * 100;
}

/** A tag's height in % of the sheet height: one line plus its padding. */
function tagHeight(pageW: number, sheetH: number): number {
  const px = Math.max(TAG_TYPE.min, pageW * TAG_TYPE.cqw);
  return sheetH ? ((px * LINE_EM + px * 0.5) / sheetH) * 100 : 0;
}

/** Line height of the words in a tag or bubble, in em, with a little to spare. */
const LINE_EM = 1.35;

/** Room over and under the words when they stand alone in the bubble. */
const SLIM_PAD_EM = 0.4;

function Bubble({ info, rect, mode, words, explore, unsure, print, view, pageW, sheetW, sheetH }: BubbleProps) {
  const b = boxOf(info, rect, MATH_PAD_PT);
  const label = explore ? "inside" : mode === "today" ? "the file says" : unsure ? "can't tell yet" : "fixed";
  let style: React.CSSProperties;
  let side: string | undefined;
  let slim = false; // the words alone on one line, when the label over them would reach the row above
  if (sheetW && print) {
    const px = Math.max(BUBBLE_TYPE.min, pageW * BUBBLE_TYPE.cqw);
    const line = textPx(words, px, 600, -0.02);
    const wide = (w: number) => ((w + 1.6 * px) / sheetW) * 100;
    const tall = (em: number) => (sheetH ? ((em * px) / sheetH) * 100 : 0);
    const label1 = textPx(label, px * 0.62, 500);
    const spot = clearBeside(b, [{ width: wide(Math.max(line, label1)), height: tall(0.62 * LINE_EM + LINE_EM + 1.2) }, { width: wide(line), height: tall(LINE_EM + SLIM_PAD_EM) }], print, view, BUBBLE_GAP_PCT);
    if (!spot) return null;
    slim = spot.size === 1;
    style = { ...placeStyle(spot.place, b), maxWidth: "none", whiteSpace: "nowrap" };
    side = spot.place.side;
  } else if (sheetW) {
    const px = Math.max(BUBBLE_TYPE.min, pageW * BUBBLE_TYPE.cqw);
    const line = Math.max(textPx(words, px, 600, -0.02), textPx(label, px * 0.62, 500));
    const width = Math.min(line + 1.6 * px, pageW * BUBBLE_TYPE.maxCqw);
    const lines = Math.ceil((line + 1.6 * px) / width);
    const height = sheetH ? ((px * 0.62 * LINE_EM + px * LINE_EM * lines + 1.2 * px) / sheetH) * 100 : 0;
    const at = besideMath(b, (width / sheetW) * 100, view, BUBBLE_GAP_PCT, height);
    const placed = placeStyle(at, b);
    style = placed.maxWidth ? { ...placed, maxWidth: `min(46cqw, ${placed.maxWidth})` } : placed;
    side = at.side;
  } else {
    style = { left: `${b.left + b.width + BUBBLE_GAP_PCT}%`, top: `${b.top + b.height / 2}%` };
  }
  return (
    <span className="pl-bubble" data-mode={mode} data-side={side} data-unsure={unsure || undefined} data-explore={explore || undefined} data-slim={slim || undefined} style={style} aria-hidden="true" key={words}>
      {!slim && <span className="pl-bubble-tag">{label}</span>}
      <span className="pl-bubble-words">{words}</span>
    </span>
  );
}
