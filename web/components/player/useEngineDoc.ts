"use client";
// Opening a worksheet: the page shows at once, the reader runs behind it. The New York page shows the result the
// same engine made ahead of time, then the live reader checks it again here and says whether it matches.
import { useCallback, useRef, useState } from "react";
import { loadEngine, readPdf, type Progress } from "@/lib/engine-client";
import { looksLikePdf, openPdf, pageTexts } from "@/lib/pdf";
import type { FractionStyle, Reading } from "@/lib/types";
import type { PageText } from "@/lib/webcopy";
import { pageInfos, type PageInfo, type PdfDoc } from "./pages";
import { sameReadings, type Baked, type FullReport } from "./report";

export const MAX_BYTES = 25 * 1024 * 1024;
export const SAMPLE_URL = "/samples/ny2023-grade3-page9.pdf";
export const SAMPLE_BAKED_URL = "/samples/baked/ny2023-grade3-page9.json";
export const SAMPLE_NAME = "New York 2023 Grade 3 math test, page 9.pdf";

export interface Doc {
  name: string;
  bytes: Uint8Array;
  pdf: PdfDoc;
  infos: PageInfo[];
  texts: PageText[];
  sample: boolean;
}

export type EngineState = "idle" | "loading" | "ready" | "failed";

export interface Problem {
  message: string;
  hint?: string;
  /** a scan or a broken file: offer the New York page */
  offerSample: boolean;
}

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

let warmed = false;

export function useEngineDoc() {
  const [doc, setDoc] = useState<Doc | null>(null);
  const [readings, setReadings] = useState<Reading[] | null>(null);
  const [engine, setEngine] = useState<EngineState>("idle");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  const [bakedReport, setBakedReport] = useState<FullReport | null>(null);
  const [styleBusy, setStyleBusy] = useState(false);
  const run = useRef(0);
  const baked = useRef<Baked | null>(null);

  /** The visitor moved toward the tool: start the reader and the page library now, so the drop feels instant. */
  const warm = useCallback(() => {
    if (warmed) return;
    warmed = true;
    void import("pdfjs-dist").catch(() => {});
    void fetchSample().catch(() => {});
    loadEngine((p) => setProgress(p)).catch((err) => {
        warmed = false; // try again on the next read
        console.error("Read It Over: the reader did not load ahead of time", err);
      });
  }, []);

  const fail = useCallback((p: Problem) => {
    setProblem(p);
    setDoc(null);
    setReadings(null);
  }, []);

  const liveRead = useCallback(
    async (id: number, d: Doc, style: FractionStyle) => {
      setEngine("loading");
      try {
        const res = await readPdf(d.bytes, d.name, style, (p) => id === run.current && setProgress(p));
        if (id !== run.current) return;
        const b = baked.current;
        if (d.sample && b) {
          const same = sameReadings(b.readings[style], res.readings);
          setCheck(
            same
              ? `Checked again in your browser: the same ${res.readings.length} readings.`
              : "Checked again in your browser: the reader here gave a different answer, so you are now seeing the live one.",
          );
        }
        setReadings(res.readings);
        setEngine("ready");
      } catch (err) {
        if (id !== run.current) return;
        console.error("Read It Over engine error", err);
        setEngine("failed");
        const raw = String((err as Error)?.message || err);
        const net = /fetch|network|import|Failed to load/i.test(raw);
        if (d.sample && baked.current) {
          setCheck(net ? "I couldn't download the reader to check this again, so the fixed PDF is not ready. Check your internet connection." : "The reader stopped while checking this page again.");
          return;
        }
        fail(
          net
            ? { message: "I couldn't download the math reader.", hint: "Check your internet connection and try again. Your file was not sent anywhere.", offerSample: false }
            : { message: "Something in this PDF tripped me up.", hint: "The file may use a layout I don't handle yet. The New York page shows what I can do.", offerSample: true },
        );
      }
    },
    [fail],
  );

  const open = useCallback(
    async (name: string, bytes: Uint8Array, style: FractionStyle, sample = false): Promise<boolean> => {
      const id = ++run.current;
      setProblem(null);
      setCheck(null);
      setReadings(null);
      setBakedReport(null);
      setStyleBusy(false);
      baked.current = null;
      if (bytes.length > MAX_BYTES) {
        fail({ message: "That file is bigger than 25 MB.", hint: "Try a smaller worksheet, or split the PDF.", offerSample: false });
        return false;
      }
      if (!looksLikePdf(bytes)) {
        fail({ message: "That file isn't a PDF.", hint: "Save the worksheet as a PDF first, then drop it here.", offerSample: true });
        return false;
      }
      let pdf: PdfDoc;
      try {
        pdf = await openPdf(bytes);
      } catch (err) {
        if (id !== run.current) return false;
        const msg = String((err as Error)?.name || err);
        fail(
          msg.includes("Password")
            ? { message: "This PDF is locked with a password.", hint: "Open it, save an unlocked copy, and try again.", offerSample: false }
            : { message: "I couldn't open this PDF.", hint: "It may be damaged. Try saving it again from the program that made it.", offerSample: true },
        );
        return false;
      }
      if (id !== run.current) return false;
      let texts: Awaited<ReturnType<typeof pageTexts>>;
      let infos: Awaited<ReturnType<typeof pageInfos>>;
      try {
        [texts, infos] = await Promise.all([pageTexts(pdf), pageInfos(pdf)]);
      } catch (err) {
        if (id !== run.current) return false;
        console.error("Could not read the PDF's pages", err);
        fail({ message: "Something in this PDF tripped me up.", hint: "Try saving it again from the program that made it.", offerSample: true });
        return false;
      }
      if (id !== run.current) return false;
      const textCount = texts.reduce((n, p) => n + p.items.filter((i) => i.str.trim()).length, 0);
      if (textCount === 0) {
        fail({
          message: texts.length > 1 ? "These pages are pictures, so I can't read them." : "This page is a picture, so I can't read it.",
          hint: "A scanned page has no text inside it. If you have the original file (Word, Google Docs), save that as a PDF and drop it here.",
          offerSample: true,
        });
        return false;
      }
      const d: Doc = { name, bytes, pdf, infos, texts, sample };
      if (sample) {
        const b = (await fetchSample().catch(() => null))?.baked ?? null;
        if (id !== run.current) return false;
        baked.current = b;
        if (b) {
          setReadings(b.readings[style]);
          setBakedReport(b.report);
          setCheck("Read ahead of time by this same reader. Checking it again here…");
        }
      }
      setDoc(d);
      void liveRead(id, d, style);
      return true;
    },
    [fail, liveRead],
  );

  const openSample = useCallback(
    async (style: FractionStyle) => {
      try {
        const { bytes } = await fetchSample();
        return await open(SAMPLE_NAME, bytes, style, true);
      } catch {
        fail({ message: "I couldn't load the New York page.", hint: "Check your internet connection and try again.", offerSample: false });
        return false;
      }
    },
    [open, fail],
  );

  /** A new fraction style: the New York page swaps at once (both styles were read ahead), then the live reader runs again. */
  const restyle = useCallback(
    async (style: FractionStyle) => {
      if (!doc) return;
      const id = ++run.current;
      setStyleBusy(true);
      if (doc.sample && baked.current) setReadings(baked.current.readings[style]);
      await liveRead(id, doc, style);
      if (id === run.current) setStyleBusy(false);
    },
    [doc, liveRead],
  );

  const reset = useCallback(() => {
    run.current++;
    setStyleBusy(false);
    setDoc(null);
    setReadings(null);
    setProblem(null);
    setCheck(null);
    setBakedReport(null);
    setEngine((e) => (e === "ready" ? "idle" : e));
  }, []);

  return { doc, readings, engine, progress, problem, check, bakedReport, styleBusy, warm, open, openSample, restyle, reset };
}
