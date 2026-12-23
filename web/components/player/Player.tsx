"use client";
// /fix as a player for your worksheet: drop a page, it appears at once, the marks light up as pdf.js reads them,
// the math glows when the engine finds it, then one play control reads the page and one switch flips Today / Fixed.
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { fixPdf } from "@/lib/engine-client";
import { cropReadings } from "@/lib/pdf";
import { buildWebCopy } from "@/lib/webcopy";
import type { FractionStyle, Reading } from "@/lib/types";
import { EASE, prefersReducedMotion, setupGsap } from "@/lib/motion/gsap";
import { getLenis } from "@/components/Motion";
import { Hero } from "./Hero";
import { PageView, type NowMark } from "./PageView";
import { Controls } from "./Controls";
import { Needs } from "./Needs";
import { Finish } from "./Finish";
import { picturePages, type FullReport } from "./report";
import {
  cueTarget,
  fixedScript,
  fixedWords,
  matchSpot,
  todayScript,
  union,
  wordRect,
  type Line,
  type Rect,
  type Mode,
  type Spot,
} from "./script";
import { partRect, step, type Key, type MathNode } from "./explore";
import { readFrom, sayOnce, type Cursor } from "./voice";
import { useEngineDoc } from "./useEngineDoc";
import "./player.css";

const EXPLORE_KEYS: Key[] = [
  "Enter",
  "Escape",
  "ArrowUp",
  "ArrowDown",
  "ArrowLeft",
  "ArrowRight",
  "Home",
  "End",
];
const FIX_DEBOUNCE_MS = 350;
const SCROLL_MARGIN_PX = 120;
const NO_VOICE = "No voice on this device, so the words light up without sound.";

function baseName(name: string) {
  return name.replace(/\.pdf$/i, "") || "worksheet";
}

function download(data: BlobPart, type: string, filename: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

type Played = Cursor & { mode: Mode };

/** Worksheets are mostly set in Helvetica or Arial, so measuring in it puts the lit word on the printed word. */
let measureCtx: CanvasRenderingContext2D | null | undefined;
function measureText(s: string): number {
  if (measureCtx === undefined) {
    measureCtx = typeof document === "undefined" ? null : document.createElement("canvas").getContext("2d");
    if (measureCtx) measureCtx.font = "100px Helvetica, Arial, sans-serif";
  }
  return measureCtx ? measureCtx.measureText(s).width : s.length;
}

export function Player() {
  const e = useEngineDoc();
  const { doc, readings, engine } = e;
  const [style, setStyle] = useState<FractionStyle>("teacher");
  const [mode, setMode] = useState<Mode>("fixed");
  // the phone dock steps aside once the finish is on screen, so it never covers the downloads
  const [moreEl, setMoreEl] = useState<HTMLDivElement | null>(null);
  const [finishInView, setFinishInView] = useState(false);
  useEffect(() => {
    if (!moreEl) return;
    const io = new IntersectionObserver(([e]) => setFinishInView(e.isIntersecting), { rootMargin: "0px 0px -45% 0px" });
    io.observe(moreEl);
    return () => io.disconnect();
  }, [moreEl]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [playing, setPlaying] = useState(false);
  const [cursor, setCursor] = useState<Played | null>(null);
  const [pressed, setPressed] = useState<{
    id: string;
    page: number;
    words: string;
    mode: Mode;
  } | null>(null);
  const [explore, setExplore] = useState<{
    id: string;
    path: number[];
    say: string;
  } | null>(null);
  const [touched, setTouched] = useState(false);
  const [live, setLive] = useState("");
  const [noVoice, setNoVoice] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [fixed, setFixed] = useState<{
    key: string;
    bytes: Uint8Array;
    report: FullReport;
  } | null>(null);
  const [fixError, setFixError] = useState<string | null>(null);
  const [cropState, setCropState] = useState<{
    key: string;
    crops: Record<string, string>;
  }>({ key: "", crops: {} });
  const [reduced] = useState(
    () => typeof window !== "undefined" && prefersReducedMotion(),
  );
  const stopVoice = useRef<(() => void) | null>(null);
  const flipFrom = useRef<DOMRect | null>(null);
  const headline = useRef<HTMLHeadingElement>(null);
  const problemRef = useRef<HTMLDivElement>(null);

  useEffect(() => () => stopVoice.current?.(), []);

  // ---- the two scripts ----
  const all = useMemo(() => readings ?? [], [readings]);
  const today = useMemo(
    () => (doc ? todayScript(doc.texts, all) : []),
    [doc, all],
  );
  const fixedLines = useMemo(
    () => (doc ? fixedScript(doc.texts, all, answers) : []),
    [doc, all, answers],
  );
  const lines = useRef<{ today: Line[]; fixed: Line[] }>({
    today: [],
    fixed: [],
  });
  useLayoutEffect(() => {
    lines.current = { today, fixed: fixedLines };
  }, [today, fixedLines]);
  const byMode = useMemo(
    () => ({ today, fixed: fixedLines }),
    [today, fixedLines],
  );

  const stop = useCallback(() => {
    stopVoice.current?.();
    stopVoice.current = null;
    setPlaying(false);
  }, []);

  const playFrom = useCallback((m: Mode, spot: Spot) => {
    stopVoice.current?.();
    setPressed(null);
    setExplore(null);
    setTouched(true);
    setPlaying(true);
    stopVoice.current = readFrom(lines.current[m], spot, {
      onWord: (c) => setCursor({ ...c, mode: m }),
      onSilent: () => {
        setNoVoice(true);
        setLive(NO_VOICE);
      },
      onEnd: () => {
        stopVoice.current = null;
        setPlaying(false);
        setCursor(null);
      },
    });
  }, []);

  const onPlay = useCallback(() => {
    if (playing) return stop();
    const spot =
      cursor && cursor.mode === mode
        ? cursor
        : cursor
          ? matchSpot(lines.current[cursor.mode], cursor, lines.current[mode])
          : { line: 0, piece: 0 };
    playFrom(mode, spot);
  }, [playing, stop, cursor, mode, playFrom]);

  // the demo: flip mid-play and carry on from the same place on the page
  const onMode = useCallback(
    (m: Mode) => {
      if (m === mode) return;
      setMode(m);
      setLive(
        m === "today"
          ? "Today: what the file says now."
          : "Fixed: the fixed reading.",
      );
      if (!cursor) return;
      const spot = matchSpot(
        lines.current[cursor.mode],
        cursor,
        lines.current[m],
      );
      if (playing) playFrom(m, spot);
      else setCursor(null);
    },
    [mode, cursor, playing, playFrom],
  );

  // ---- the line the page camera follows: only while the voice plays ----
  const focus: { page: number; rect: Rect } | null = useMemo(() => {
    if (!playing || !cursor) return null;
    const line = byMode[cursor.mode][cursor.line];
    const here = line?.pieces[cursor.piece];
    if (!line || !here) return null;
    const onPage = line.pieces.filter((x) => x.page === here.page);
    return { page: here.page, rect: onPage.reduce((r, x) => union(r, x.rect), here.rect) };
  }, [playing, cursor, byMode]);

  // ---- what is lit on the page ----
  const now: (NowMark & { page: number }) | null = useMemo(() => {
    if (cursor) {
      const piece = byMode[cursor.mode][cursor.line]?.pieces[cursor.piece];
      if (!piece) return null;
      if (piece.mathId)
        return {
          page: piece.page,
          rect: piece.rect,
          mathId: piece.mathId,
          words: piece.text,
          mode: cursor.mode,
        };
      return {
        page: piece.page,
        rect: wordRect(piece, cursor.from, cursor.to, measureText),
        mode: cursor.mode,
      };
    }
    if (pressed) {
      const r = all.find((x) => x.id === pressed.id);
      if (r)
        return {
          page: r.page,
          rect: r.bbox,
          mathId: r.id,
          words: pressed.words,
          mode: pressed.mode,
        };
    }
    return null;
  }, [cursor, pressed, all, byMode]);

  const caption = useMemo(() => {
    if (!cursor) return null;
    const line = byMode[cursor.mode][cursor.line];
    const piece = line?.pieces[cursor.piece];
    if (!line || !piece) return null;
    const a = piece.start + cursor.from;
    const b = piece.start + cursor.to;
    return {
      before: line.text.slice(0, a),
      word: line.text.slice(a, b),
      after: line.text.slice(b),
    };
  }, [cursor, byMode]);

  // keep the lit word in view
  useEffect(() => {
    if (!now) return;
    const el = document.querySelector<HTMLElement>(
      `.pl-page[data-page="${now.page}"] ${now.mathId ? `[data-id="${now.mathId}"]` : ".pl-now"}`,
    );
    if (!el) return;
    const r = el.getBoundingClientRect();
    const dock = window.innerWidth < 1024 ? 150 : 0;
    if (
      r.top > SCROLL_MARGIN_PX &&
      r.bottom < window.innerHeight - SCROLL_MARGIN_PX - dock
    )
      return;
    const lenis = getLenis();
    const target = window.scrollY + r.top - window.innerHeight * 0.38;
    if (lenis) lenis.scrollTo(target, { duration: 0.7 });
    else
      window.scrollTo({ top: target, behavior: reduced ? "auto" : "smooth" });
  }, [now, reduced]);

  // ---- open a file ----
  const startFile = useCallback(
    async (file: File, from: DOMRect | null) => {
      stop();
      setCursor(null);
      setAnswers({});
      setFixed(null);
      setFixError(null);
      setTouched(false);
      flipFrom.current = from;
      setLive(`Opening ${file.name}.`);
      const bytes = new Uint8Array(await file.arrayBuffer());
      await e.open(file.name, bytes, style);
    },
    [e, style, stop],
  );

  const startSample = useCallback(
    async (from: DOMRect | null) => {
      stop();
      setCursor(null);
      setAnswers({});
      setFixed(null);
      setFixError(null);
      setTouched(false);
      flipFrom.current = from;
      setLive("Opening the New York page.");
      await e.openSample(style);
    },
    [e, style, stop],
  );

  // the whole screen takes a drop, at any time
  useEffect(() => {
    let depth = 0;
    const hasFile = (ev: DragEvent) =>
      !!ev.dataTransfer && [...ev.dataTransfer.types].includes("Files");
    const enter = (ev: DragEvent) => {
      if (!hasFile(ev)) return;
      depth++;
      e.warm();
      setDragging(true);
    };
    const over = (ev: DragEvent) => {
      if (hasFile(ev)) ev.preventDefault();
    };
    const leave = () => {
      depth = Math.max(0, depth - 1);
      if (!depth) setDragging(false);
    };
    const drop = (ev: DragEvent) => {
      if (!hasFile(ev)) return;
      ev.preventDefault();
      depth = 0;
      setDragging(false);
      const f = ev.dataTransfer?.files?.[0];
      const tile = document.querySelector<HTMLElement>(
        '[data-testid="choose"]',
      );
      if (f) void startFile(f, tile?.getBoundingClientRect() ?? null);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, [e, startFile]);

  // the dropped page flies from the tile to its place, then focus goes to the headline
  const docKey = doc ? `${doc.name}:${doc.bytes.length}` : "";
  useLayoutEffect(() => {
    if (!docKey) return;
    headline.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    const from = flipFrom.current;
    flipFrom.current = null;
    const el = document.querySelector<HTMLElement>(".pl-page");
    if (!from || !el || prefersReducedMotion()) return;
    const to = el.getBoundingClientRect();
    if (!to.width) return;
    const g = setupGsap();
    const tween = g.from(el, {
      x: from.left - to.left,
      y: from.top - to.top,
      scale: from.width / to.width,
      rotate: -3,
      transformOrigin: "0 0",
      duration: 0.8,
      ease: EASE.rise,
      clearProps: "transform",
    });
    return () => {
      tween.kill();
    };
  }, [docKey]);

  useEffect(() => {
    if (e.problem) problemRef.current?.focus();
  }, [e.problem]);

  // ---- status ----
  const unsure = all.filter((r) => r.status !== "ok");
  const left = unsure.filter((r) => !answers[r.id]).length;
  const readCount = all.length - left;
  const working = !!doc && !readings;
  const title = !doc
    ? ""
    : working
      ? "Reading your page…"
      : all.length === 0
        ? "I didn't find any math here."
        : `I found ${all.length} ${all.length === 1 ? "piece" : "pieces"} of math.`;
  const sub = working
    ? e.progress && engine === "loading"
      ? `Getting the reader ready: ${e.progress.label.toLowerCase()}.`
      : "Getting the reader ready."
    : left
      ? `${left} ${left === 1 ? "needs" : "need"} you before the PDF is done.`
      : all.length
        ? "Press play, then flip the switch while it reads."
        : "There were no fractions, powers or roots on this page.";

  const resultNote =
    doc && readings
      ? `${title} ${left ? `${left} ${left === 1 ? "needs" : "need"} your choice.` : ""}`.trim()
      : "";

  // pictures of the "Can't tell" marks for their cards
  const unsureKey = unsure.map((r) => r.id).join(",");
  useEffect(() => {
    if (!doc || !unsureKey) return;
    let liveRun = true;
    const key = `${docKey}|${unsureKey}`;
    cropReadings(doc.pdf, unsure)
      .then((c) => liveRun && setCropState({ key, crops: c }))
      .catch((err) => console.error("crop failed", err));
    return () => {
      liveRun = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc, docKey, unsureKey]);
  const crops =
    cropState.key === `${docKey}|${unsureKey}` ? cropState.crops : {};

  // ---- the fixed PDF is written as soon as the live reader is done, and again after each answer ----
  const fixKey = `${style}|${JSON.stringify(answers)}|${all.map((r) => r.id).join(",")}`;
  useEffect(() => {
    if (!doc || !readings || engine !== "ready") return;
    if (fixed?.key === fixKey) return;
    let liveRun = true;
    const t = setTimeout(() => {
      fixPdf(doc.bytes, readings, answers)
        .then((res) => {
          if (!liveRun) return;
          setFixed({
            key: fixKey,
            bytes: res.bytes,
            report: res.report as FullReport,
          });
          setFixError(null);
        })
        .catch((err) => {
          if (!liveRun) return;
          console.error("fix failed", err);
          setFixError(
            "I couldn't write the fixed PDF. Your original file is unchanged. The web copy still works.",
          );
        });
    }, FIX_DEBOUNCE_MS);
    return () => {
      liveRun = false;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc, readings, engine, fixKey]);

  const report: FullReport | null = useMemo(() => {
    if (!doc) return null;
    const base = fixed?.report ?? e.bakedReport;
    const counts = doc.texts.map(
      (t) => t.items.filter((i) => i.str.trim()).length,
    );
    return { ...(base ?? {}), pages_picture_only: picturePages(base, counts) };
  }, [doc, fixed, e.bakedReport]);

  const onPdf = useCallback(() => {
    if (!doc || !fixed) return;
    download(
      fixed.bytes as BlobPart,
      "application/pdf",
      `${baseName(doc.name)} - read it over.pdf`,
    );
    const n = fixed.report.formulas_written?.length ?? 0;
    setLive(
      `Fixed PDF saved: ${n} math ${n === 1 ? "piece" : "pieces"} tagged. Check your downloads.`,
    );
  }, [doc, fixed]);

  const onWeb = useCallback(() => {
    if (!doc) return;
    const html = buildWebCopy(baseName(doc.name), doc.texts, all, answers);
    download(html, "text/html", `${baseName(doc.name)} - web copy.html`);
    setLive("Web copy saved. Check your downloads.");
  }, [doc, all, answers]);

  const onStyle = useCallback(
    (s: FractionStyle) => {
      stop();
      setCursor(null);
      setStyle(s);
      setLive(
        s === "teacher"
          ? "Fractions are now said like four fourths."
          : "Fractions are now said like four over four.",
      );
      void e.restyle(s);
    },
    [e, stop],
  );

  const onAnswer = useCallback((id: string, text: string | null) => {
    setAnswers((a) => {
      const next = { ...a };
      if (text) next[id] = text;
      else delete next[id];
      return next;
    });
    setLive(text ? `Done. It will say: ${text}.` : "Cleared. Pick again.");
  }, []);

  const say = useCallback(
    (text: string) => {
      stop();
      setCursor(null);
      setLive(text);
      stopVoice.current = sayOnce(text);
    },
    [stop],
  );

  // ---- a piece of math on the page ----
  const ownText = useCallback(
    (id: string) => {
      for (const l of today)
        for (const p of l.pieces) if (p.mathId === id) return p.text;
      return "";
    },
    [today],
  );

  // while the page plays, every piece of math wears what it says in the current mode, so a still frame shows Today vs Fixed
  const tags = useMemo(
    () =>
      playing || cursor
        ? Object.fromEntries(
            all.map((r) => [
              r.id,
              mode === "today" ? ownText(r.id) || "nothing" : fixedWords(r, answers, ownText(r.id)).text,
            ]),
          )
        : null,
    [playing, cursor, all, mode, ownText, answers],
  );

  const onMathPress = useCallback(
    (r: Reading) => {
      stop();
      setCursor(null);
      setExplore(null);
      setTouched(true);
      const words =
        mode === "today"
          ? ownText(r.id) || "nothing"
          : fixedWords(r, answers, ownText(r.id)).text;
      setPressed({ id: r.id, page: r.page, words, mode });
      setLive(words);
      stopVoice.current = sayOnce(words, () =>
        setPressed((p) => (p?.id === r.id ? null : p)),
      );
    },
    [stop, mode, ownText, answers],
  );

  const onMathKey = useCallback(
    (r: Reading, ev: React.KeyboardEvent<HTMLButtonElement>) => {
      const k = ev.key as Key;
      if (r.status !== "ok" && !answers[r.id] && k === "Enter") {
        ev.preventDefault();
        const card = document.getElementById(`pl-need-${r.id}`);
        card?.focus();
        card?.scrollIntoView({
          block: "center",
          behavior: reduced ? "auto" : "smooth",
        });
        return;
      }
      const inside = explore?.id === r.id;
      if (!EXPLORE_KEYS.includes(k) || (!inside && k !== "Enter")) return;
      ev.preventDefault();
      stop();
      setCursor(null);
      setPressed(null);
      setTouched(true);
      const res = step(
        r.tree as MathNode,
        inside ? explore.path : null,
        k,
        style,
      );
      setExplore(res.path ? { id: r.id, path: res.path, say: res.say } : null);
      setLive(res.say);
      stopVoice.current = sayOnce(res.say);
    },
    [answers, explore, reduced, stop, style],
  );

  const onMathBlur = useCallback(
    (r: Reading) => setExplore((x) => (x?.id === r.id ? null : x)),
    [],
  );

  const again = useCallback(() => {
    stop();
    setCursor(null);
    setAnswers({});
    setFixed(null);
    e.reset();
    setLive("Ready for another worksheet.");
  }, [e, stop]);

  const cueId = useMemo(
    () => (!touched && doc ? cueTarget(doc.texts, all) : null),
    [touched, doc, all],
  );
  const ready = !!readings && (today.length > 0 || fixedLines.length > 0);

  // ---- screens ----
  const liveRegion = (
    <>
      <div
        className="sr-only"
        role="status"
        aria-live="polite"
        data-testid="status"
      >
        {live}
      </div>
      <div
        className="sr-only"
        role="status"
        aria-live="polite"
        data-testid="result-status"
      >
        {resultNote}
      </div>
    </>
  );
  const hint = (
    <p id="pl-math-hint" className="sr-only">
      Space to hear it. Enter to go inside, arrows to move, Escape to come out.
    </p>
  );

  if (e.problem) {
    return (
      <div className="pl-root">
        {liveRegion}
        <div
          className="pl-problem"
          ref={problemRef}
          tabIndex={-1}
          role="alert"
          data-testid="problem"
        >
          <h1 className="pl-problem-title">{e.problem.message}</h1>
          {e.problem.hint && <p className="pl-sub">{e.problem.hint}</p>}
          <div className="pl-problem-actions">
            {e.problem.offerSample && (
              <button
                type="button"
                className="pl-btn pl-btn-big"
                onClick={() => void startSample(null)}
                data-testid="problem-sample"
              >
                Use the New York page
              </button>
            )}
            <button
              type="button"
              className="pl-btn-quiet pl-btn-big"
              onClick={again}
              data-testid="problem-again"
            >
              Try another file
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="pl-root" data-dragging={dragging || undefined}>
        {liveRegion}
        <Hero
          onFile={(f, from) => void startFile(f, from)}
          onSample={(from) => void startSample(from)}
          onIntent={e.warm}
          dragging={dragging}
        />
      </div>
    );
  }

  const needs = (
    <Needs
      items={unsure}
      answers={answers}
      crops={crops}
      onHear={say}
      onAnswer={onAnswer}
    />
  );
  const finish = (
    <Finish
      found={all.length}
      read={readCount}
      left={left}
      report={report}
      fixReady={!!fixed && fixed.key === fixKey}
      fixError={fixError}
      style={style}
      styleBusy={e.styleBusy}
      onStyle={onStyle}
      onPdf={onPdf}
      onWeb={onWeb}
      onAgain={again}
    />
  );

  return (
    <div
      className="pl-root pl-open"
      data-working={working || undefined}
      data-mode={mode}
      data-playing={playing || cursor ? true : undefined}
    >
      {liveRegion}
      {hint}
      <div className="pl-grid">
        <div className="pl-top">
          <aside className="pl-side">
            <p className="pl-file">
              {doc.sample
                ? "New York 2023, Grade 3 math test, page 8"
                : doc.name}
            </p>
            <h1
              ref={headline}
              tabIndex={-1}
              className="pl-title"
              data-testid="headline"
            >
              {title}
            </h1>
            <p className="pl-sub" data-testid="sub">
              {sub}
            </p>
            {e.check && (
              <p className="pl-check" data-testid="check">
                {e.check}
              </p>
            )}
            <div className="pl-side-controls">
              <Controls
                playing={playing}
                ready={ready}
                mode={mode}
                onPlay={onPlay}
                onMode={onMode}
                caption={caption}
              />
              {noVoice && (
                <p className="pl-novoice" data-testid="no-voice">
                  {NO_VOICE}
                </p>
              )}
            </div>
          </aside>

          <div className="pl-pages" aria-label="Your worksheet">
            {doc.infos.map((info) => (
              <PageView
                key={`${docKey}-${info.n}`}
                pdf={doc.pdf}
                info={info}
              focus={focus && focus.page === info.n ? focus.rect : null}
                items={doc.texts[info.n - 1]?.items ?? []}
                readings={all.filter((r) => r.page === info.n)}
                answers={answers}
                drawings={
                  report?.pages_with_unread_drawings?.find(
                    (d) => d.page === info.n,
                  )?.drawings ?? []
                }
                pictureOnly={!!report?.pages_picture_only?.includes(info.n)}
                now={now && now.page === info.n ? now : null}
                explore={
                  explore &&
                  all.find((r) => r.id === explore.id)?.page === info.n
                    ? {
                        id: explore.id,
                        rect: partRect(
                          all.find((r) => r.id === explore.id)!,
                          explore.path,
                        ),
                        say: explore.say,
                      }
                    : null
                }
                cueId={cueId}
                tags={tags}
                tagMode={mode}
                reduced={reduced}
                onMathKey={onMathKey}
                onMathPress={onMathPress}
                onMathBlur={onMathBlur}
              />
            ))}
          </div>
        </div>

        <div className="pl-more" ref={setMoreEl}>
          {needs}
          {finish}
        </div>
      </div>

      <div className="pl-dock" data-away={finishInView || undefined} inert={finishInView || undefined}>
        <Controls
          playing={playing}
          ready={ready}
          mode={mode}
          onPlay={onPlay}
          onMode={onMode}
          caption={caption}
          dock
        />
      </div>
    </div>
  );
}
