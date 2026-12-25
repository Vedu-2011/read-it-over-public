"use client";
// Opening a worksheet: the first page shows at once, then the reader works through the file one page at a time behind it.
// The New York page shows the result the same engine made ahead of time, then the live reader checks it again here and
// says whether it matches. Its fixed PDF was made ahead of time too, so it can be saved at once.
import { useCallback, useRef, useState, useEffect } from "react";
import { EngineStopped, hurryOldWork, loadEngine, openInEngine, readPage, type Progress } from "@/lib/engine-client";
import { openPdf, pageText } from "@/lib/pdf";
import type { FractionStyle, Reading } from "@/lib/types";
import type { PageText } from "@/lib/webcopy";
import { pageInfo, type PageInfo, type PdfDoc } from "./pages";
import {
  DAMAGED, FAILED_PAGE, NO_FACTS, NO_READER, SCAN, TRIPPED,
  engineProblem, openProblem, fileProblem, type PageRead, type Problem,
} from "./reading";
import { sameReadings, type Baked, type FullReport } from "./report";

export const SAMPLE_URL = "/samples/ny2023-grade3-page9.pdf";
export const SAMPLE_BAKED_URL = "/samples/baked/ny2023-grade3-page9.json";
/** The sample's fixed PDF, made by web/scripts/bake-sample.py with the same engine and the same steps as here. */
export const SAMPLE_FIXED_URL = "/samples/baked/ny2023-grade3-page9-fixed.pdf";
export const SAMPLE_NAME = "New York 2023 Grade 3 math test, page 8.pdf";

const CHECKING = "I read this page earlier. Checking it again here…";
const CHECKING_BOTH = "I read this page and wrote its fixed PDF earlier. Checking the readings again here…";
const NOT_CHECKED = "I couldn't download the reader to check this again. Check your internet connection.";
const NOT_CHECKED_NO_PDF = "I couldn't download the reader to check this again, so the fixed PDF is not ready. Check your internet connection.";

/** One page may take this long before I give up on it and move to the next. */
const PAGE_TIMEOUT_MS = 90_000;
/** After this many stuck pages the rest of the file is marked as not read instead of making the teacher wait. */
const MAX_STOPS = 2;
/** How long work for an older file may hold up a newer one before the reader starts again. */
const OLD_WORK_GRACE_MS = 15_000;
/** New pages are put on the screen in groups this long apart, so a long file never redraws the list 60 times. */
const SHOW_EVERY_MS = 200;

export interface Doc {
  id: number;
  name: string;
  bytes: Uint8Array;
  pdf: PdfDoc;
  /** pages in the file; infos and texts fill up to it */
  count: number;
  infos: PageInfo[];
  texts: PageText[];
  sample: boolean;
}

/** loading = the reader itself is still coming down; reading = it is working through the pages */
export type EngineState = "idle" | "loading" | "reading" | "ready" | "failed";

let sampleCache: Promise<{ bytes: Uint8Array; baked: Baked | null }> | null = null;
function fetchSample() {
  if (!sampleCache) {
    sampleCache = Promise.all([
      fetch(SAMPLE_URL).then((r) => {
        if (!r.ok) throw new Error(`sample ${r.status}`);
        return r.arrayBuffer();
      }),
      fetch(SAMPLE_BAKED_URL)
        .then((r) => (r.ok ? (r.json() as Promise<Baked>) : null))
        .catch(() => null),
    ]).then(([buf, baked]) => ({ bytes: new Uint8Array(buf), baked }));
    sampleCache.catch(() => {
      sampleCache = null;
    });
  }
  return sampleCache;
}

let fixedCache: Promise<Uint8Array | null> | null = null;
/** The ready fixed PDF, or null: then the reader here writes one, as it does for any other file. */
function fetchSampleFixed() {
  if (!fixedCache) {
    fixedCache = fetch(SAMPLE_FIXED_URL)
      .then(async (r) => {
        const bytes = r.ok ? new Uint8Array(await r.arrayBuffer()) : null;
        return bytes && !fileProblem(bytes) ? bytes : null;
      })
      .catch(() => null)
      .then((bytes) => {
        if (!bytes) fixedCache = null; // try again the next time the page is opened
        return bytes;
      });
  }
  return fixedCache;
}

const bakedPage = (b: Baked, style: FractionStyle): PageRead => ({ readings: b.readings[style], facts: NO_FACTS, failed: false });
const hasText = (t: PageText) => t.items.some((i) => i.str.trim());
/** Timings anyone can check in the browser's performance panel; the speed test reads the same marks. */
const mark = (name: string) => performance.mark(`rio:${name}`);

let warmed = false;
/** The file on the screen. A new fraction style starts a new reading run but keeps the same file. */
let openId = 0;
/** Every reading run on this site gets its own number, also after leaving /fix and coming back: the reader keeps running
 *  between pages, so two files must never share one. */
let lastRun = 0;
export const stillOpen = (id: number) => openId === id;

export interface Ahead {
  doc: number;
  bytes: Uint8Array;
  report: FullReport;
  readings: Reading[];
}

export function useEngineDoc() {
  const [doc, setDoc] = useState<Doc | null>(null);
  const [pages, setPages] = useState<(PageRead | null)[]>([]);
  const [engine, setEngine] = useState<EngineState>("idle");
  const [readingPage, setReadingPage] = useState(0);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  const run = useRef(0);
  const asks = useRef(0); // counts the files asked for, so an older one that comes in late never wins
  const opening = useRef(0); // the run that is opening a new file right now
  const spoken = useRef<FractionStyle>("teacher"); // how fractions are said, as last picked
  const [coming, setComing] = useState(false); // a new file is on its way in: the old one is done with
  const baked = useRef<Baked | null>(null);
  /** The sample's fixed PDF, made ahead of time: true only for these readings, with nothing answered or added. */
  const [ahead, setAhead] = useState<Ahead | null>(null);
  const hasAhead = useRef(false);

  // leaving /fix stops the reading, so an old file never slows down or mixes with the next one
  useEffect(() => () => {
    run.current = ++lastRun;
    asks.current++;
    openId = 0;
  }, []);

  /** The visitor moved toward the tool: start the reader and the page library now, so the drop feels instant. */
  const warm = useCallback(() => {
    if (warmed) return;
    warmed = true;
    void import("pdfjs-dist").catch(() => {});
    void fetchSample().catch(() => {});
    void fetchSampleFixed();
    loadEngine((p) => setProgress(p)).catch((err) => {
      warmed = false; // try again on the next read
      console.error("Read It Over: the reader did not load ahead of time", err);
    });
  }, []);

  const fail = useCallback((p: Problem) => {
    run.current = ++lastRun;
    openId = 0;
    setComing(false);
    setProblem(p);
    setCheck(null);
    setDoc((old) => {
      void old?.pdf.loadingTask.destroy();
      return null;
    });
    setPages([]);
    setEngine("idle");
  }, []);

  /** Reads every page in order. A page that breaks or hangs is marked and passed; it never stops the rest. */
  const readAll = useCallback(
    async (id: number, d: Doc, style: FractionStyle) => {
      const live = () => id === run.current;
      const skip: number[] = [];
      const result: (PageRead | null)[] = Array(d.count).fill(null);
      const put = (n: number, page: PageRead) => {
        result[n - 1] = page;
        setPages((old) => {
          const next = old.length === d.count ? [...old] : Array<PageRead | null>(d.count).fill(null);
          next[n - 1] = page;
          return next;
        });
      };
      setEngine("loading");
      setReadingPage(0);
      let known: number;
      try {
        hurryOldWork(OLD_WORK_GRACE_MS);
        const start = async () => {
          await loadEngine((p) => live() && setProgress(p));
          if (!live()) return 0;
          mark("reader-ready");
          return (await openInEngine(d.id, d.bytes, d.name, skip)).pages;
        };
        // stopped here = something older was stuck and took the reader down with it, so this file gets a fresh one
        known = await start().catch((err) => {
          if (!live() || !(err instanceof EngineStopped)) throw err;
          return start();
        });
      } catch (err) {
        if (!live()) return;
        console.error("Read It Over: could not start reading", err);
        const why = engineProblem(String((err as Error)?.message || err));
        if (d.sample && baked.current) {
          setEngine("failed");
          setCheck(
            why === NO_READER
              ? hasAhead.current && style === "teacher" ? NOT_CHECKED : NOT_CHECKED_NO_PDF
              : "The reader stopped while checking this page again.",
          );
          return;
        }
        fail(why);
        return;
      }
      if (!live()) return;
      setEngine("reading");

      for (let n = 1; n <= d.count; n++) {
        setReadingPage(n);
        if (n > known || skip.length >= MAX_STOPS) {
          put(n, FAILED_PAGE);
          continue;
        }
        try {
          const res = await readPage(d.id, n, style, PAGE_TIMEOUT_MS);
          if (!live()) return;
          put(n, { readings: res.readings, facts: res.facts, failed: false });
          mark(`page-${n}`);
        } catch (err) {
          if (!live()) return;
          console.error(`Read It Over: page ${n} stopped the reader`, err);
          const why = engineProblem(String((err as Error)?.message || err));
          if (why !== TRIPPED && why !== NO_READER) return fail(why); // the file itself is locked, so no page will open
          put(n, FAILED_PAGE);
          if (err instanceof EngineStopped) {
            skip.push(n);
            try {
              await openInEngine(d.id, d.bytes, d.name, skip);
            } catch (again) {
              if (!live()) return;
              console.error("Read It Over: the reader did not come back", again);
              fail(engineProblem(String((again as Error)?.message || again)));
              return;
            }
            if (!live()) return;
          }
        }
      }

      const done = result as PageRead[];
      if (d.sample && baked.current) {
        const found = done.flatMap((p) => p.readings);
        setCheck(
          sameReadings(baked.current.readings[style], found)
            ? `Checked again in your browser: the same ${found.length} readings.`
            : "Checked again in your browser: the reader here gave a different answer, so you are now seeing the live one.",
        );
      } else if (done.every((p) => p.failed)) {
        fail(TRIPPED);
        return;
      } else if (done.every((p) => p.facts.picture || p.facts.blank)) {
        fail({ ...SCAN, message: d.count > 1 ? "Every page in this file is a picture, so I can't read it." : "This page is a picture, so I can't read it." });
        return;
      }
      setEngine("ready");
      mark("all-pages");
    },
    [fail],
  );

  /** The rest of the pages' sizes and text, put on the screen in groups. */
  const showRest = useCallback(
    async (d: Doc) => {
      const infos = [...d.infos];
      const texts = [...d.texts];
      let shown = performance.now();
      try {
        for (let n = infos.length + 1; n <= d.count; n++) {
          infos.push(await pageInfo(d.pdf, n));
          // a page whose text can't be pulled out still shows, and the reader has its own say about it
          texts.push(await pageText(d.pdf, n).catch(() => ({ page: n, items: [] })));
          if (!stillOpen(d.id)) return;
          if (n === d.count || performance.now() - shown > SHOW_EVERY_MS) {
            shown = performance.now();
            const [i, t] = [[...infos], [...texts]];
            setDoc((old) => (old?.id === d.id ? { ...old, infos: i, texts: t } : old));
          }
        }
      } catch (err) {
        if (!stillOpen(d.id)) return;
        console.error("Could not read the PDF's pages", err);
        fail(DAMAGED);
      }
    },
    [fail],
  );

  const open = useCallback(
    async (name: string, bytes: Uint8Array, sample = false): Promise<boolean> => {
      asks.current++;
      const id = (run.current = ++lastRun);
      opening.current = id;
      const live = () => id === run.current;
      baked.current = null;
      const wrong = fileProblem(bytes);
      if (wrong) {
        fail(wrong);
        return false;
      }
      setComing(true);
      let pdf: PdfDoc | null = null;
      const infos: PageInfo[] = [];
      const texts: PageText[] = [];
      try {
        pdf = await openPdf(bytes);
        // normally one page; a file that starts with pictures is looked through until a page with text turns up
        for (let n = 1; n <= pdf.numPages && live(); n++) {
          infos.push(await pageInfo(pdf, n));
          texts.push(await pageText(pdf, n));
          if (hasText(texts[n - 1])) break;
        }
      } catch (err) {
        void pdf?.loadingTask.destroy();
        if (!live()) return false;
        console.error("Could not open the PDF", err);
        fail(openProblem(String(err)));
        return false;
      }
      const b = sample ? ((await fetchSample().catch(() => null))?.baked ?? null) : null;
      if (!live()) {
        void pdf.loadingTask.destroy();
        return false;
      }
      if (!texts.some(hasText)) {
        void pdf.loadingTask.destroy();
        fail(SCAN);
        return false;
      }
      opening.current = 0;
      const style = spoken.current; // it may have been changed while the file was opening
      const d: Doc = { id, name, bytes, pdf, count: pdf.numPages, infos, texts, sample };
      baked.current = b;
      hasAhead.current = false;
      setAhead(null);
      openId = id;
      setComing(false);
      setProblem(null);
      setCheck(b ? CHECKING : null);
      setPages(b ? [bakedPage(b, style)] : Array(d.count).fill(null));
      setDoc((old) => {
        void old?.pdf.loadingTask.destroy();
        return d;
      });
      mark("open");
      if (b) {
        void fetchSampleFixed().then((ready) => {
          if (!ready || !stillOpen(id)) return;
          hasAhead.current = true;
          setAhead({ doc: id, bytes: ready, report: b.report, readings: b.readings.teacher });
          if (spoken.current !== "teacher") return; // the ready file says fractions the other way, so it is not this one's
          setCheck((now) => (now === CHECKING ? CHECKING_BOTH : now === NOT_CHECKED_NO_PDF ? NOT_CHECKED : now));
        });
      }
      void showRest(d);
      void readAll(id, d, style);
      return true;
    },
    [fail, readAll, showRest],
  );

  const openSample = useCallback(
    async () => {
      const asked = ++asks.current;
      try {
        const { bytes } = await fetchSample();
        if (asked !== asks.current) return false; // another file was dropped meanwhile
        return await open(SAMPLE_NAME, bytes, true);
      } catch {
        if (asked !== asks.current) return false;
        fail({ message: "I couldn't load the New York page.", hint: "Check your internet connection and try again.", offerSample: false });
        return false;
      }
    },
    [open, fail],
  );

  /** A new fraction style: the New York page swaps at once (both styles were read ahead), then the live reader runs again.
   *  A dropped file keeps its old words on each page until that page has been read again. */
  const restyle = useCallback(
    async (style: FractionStyle) => {
      spoken.current = style;
      if (!doc || (opening.current && opening.current === run.current)) return; // a file on its way in is read in this style anyway
      const id = (run.current = ++lastRun);
      if (doc.sample && baked.current) setPages([bakedPage(baked.current, style)]);
      await readAll(id, doc, style);
    },
    [doc, readAll],
  );

  /** Something else was just picked: a New York page still on its way must not land on top of it. */
  const newer = useCallback(() => {
    asks.current++;
  }, []);

  const reset = useCallback(() => {
    asks.current++;
    run.current = ++lastRun;
    openId = 0;
    setComing(false);
    setDoc((old) => {
      void old?.pdf.loadingTask.destroy();
      return null;
    });
    setPages([]);
    setProblem(null);
    setCheck(null);
    setEngine("idle");
  }, []);

  return { doc, pages, ahead, engine, coming, readingPage, progress, problem, check, warm, open, openSample, restyle, reset, fail, newer };
}
