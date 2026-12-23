"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { fixPdf, readPdf, type Progress } from "@/lib/engine-client";
import { safeMathml } from "@/lib/mathml";
import { cropReadings, looksLikePdf, openPdf, pageTexts } from "@/lib/pdf";
import { orderForReview, whyText } from "@/lib/readings";
import type { FixReport, FractionStyle, Reading } from "@/lib/types";
import { buildWebCopy, type PageText } from "@/lib/webcopy";

const MAX_BYTES = 25 * 1024 * 1024;
const SAMPLE_URL = "/samples/ny2023-grade3-page9.pdf";
const SAMPLE_NAME = "New York 2023 Grade 3 math test, page 9.pdf";

type Phase =
  | { kind: "idle" }
  | { kind: "loading"; progress: Progress | null }
  | { kind: "reading" }
  | { kind: "results" }
  | { kind: "error"; message: string; hint?: string };

type Choice = { kind: "guess" } | { kind: "skip" } | { kind: "typed"; text: string };

interface Doc {
  name: string;
  bytes: Uint8Array;
  readings: Reading[];
  crops: Record<string, string>;
  texts: PageText[];
}

function baseName(name: string) {
  return name.replace(/\.pdf$/i, "").replace(/[^\w\- ]+/g, "").trim() || "worksheet";
}

function download(data: BlobPart, type: string, filename: string) {
  const url = URL.createObjectURL(new Blob([data], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export function FixTool() {
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });
  const [doc, setDoc] = useState<Doc | null>(null);
  const [choices, setChoices] = useState<Record<string, Choice>>({});
  const [over, setOver] = useState(false);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState<"pdf" | "web" | null>(null);
  const [restyling, setRestyling] = useState(false);
  const [report, setReport] = useState<FixReport | null>(null);
  const [fixError, setFixError] = useState<string | null>(null);
  const [style, setStyle] = useState<FractionStyle>("teacher");
  const styleRef = useRef<FractionStyle>("teacher");
  const runId = useRef(0); // only the newest file's results are shown if two are dropped quickly
  const inputRef = useRef<HTMLInputElement>(null);
  const resultsRef = useRef<HTMLHeadingElement>(null);
  const errorRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (phase.kind === "results") resultsRef.current?.focus();
    if (phase.kind === "error") errorRef.current?.focus();
  }, [phase.kind]);

  const fail = useCallback((message: string, hint?: string) => {
    setPhase({ kind: "error", message, hint });
    setStatus(message);
  }, []);

  const run = useCallback(
    async (name: string, bytes: Uint8Array) => {
      const id = ++runId.current;
      const stale = () => id !== runId.current;
      setDoc(null);
      setReport(null);
      setFixError(null);
      setChoices({});
      if (bytes.length > MAX_BYTES) return fail("That file is bigger than 25 MB.", "Try a smaller worksheet, or split the PDF.");
      if (!looksLikePdf(bytes)) return fail("That file isn't a PDF.", "Save the worksheet as a PDF first, then drop it here.");

      let pdf;
      try {
        pdf = await openPdf(bytes);
      } catch (err) {
        const msg = String((err as Error)?.name || err);
        if (msg.includes("Password")) return fail("This PDF is locked with a password.", "Open it, save an unlocked copy, and try again.");
        return fail("I couldn't open this PDF.", "It may be damaged. Try saving it again from the program that made it.");
      }
      if (stale()) return;
      const texts = await pageTexts(pdf);
      const textCount = texts.reduce((n, p) => n + p.items.filter((i) => i.str.trim()).length, 0);
      if (textCount === 0) {
        return fail(
          texts.length > 1 ? "These pages are pictures. I can't read them yet." : "This page is a picture. I can't read it yet.",
          "A scanned page has no text inside it. If you have the original file (Word, Google Docs), export that as a PDF instead.",
        );
      }

      setRestyling(false);
      setPhase({ kind: "loading", progress: null });
      setStatus("Loading the math reader.");
      let readings: Reading[];
      try {
        const res = await readPdf(bytes, name, styleRef.current, (p) => {
          if (stale()) return;
          setPhase({ kind: "loading", progress: p });
          setStatus(`Loading the math reader, step ${p.step} of ${p.total}: ${p.label}.`);
          if (p.step === p.total) {
            // the next thing the worker does after its last load step is the reading itself
            setTimeout(() => setPhase((ph) => (ph.kind === "loading" ? { kind: "reading" } : ph)), 0);
          }
        });
        readings = res.readings;
      } catch (err) {
        if (stale()) return;
        console.error("Read It Over engine error", err);
        const raw = String((err as Error)?.message || err);
        if (/fetch|network|importScripts|Failed to load/i.test(raw)) {
          return fail("I couldn't download the math reader.", "Check your internet connection and try again. Your file was not sent anywhere.");
        }
        return fail("Something in this PDF tripped me up.", "Try another file. If it keeps happening, the PDF may use a layout I don't handle yet.");
      }
      if (stale()) return;
      setPhase({ kind: "reading" });
      setStatus("Cutting out a picture of each expression.");
      let crops: Record<string, string> = {};
      try {
        crops = Object.fromEntries(Object.entries(await cropReadings(pdf, readings)).map(([id, c]) => [id, c.src]));
      } catch (err) {
        console.error("crop failed", err);
      }
      if (stale()) return;
      setDoc({ name, bytes, readings: orderForReview(readings), crops, texts });
      const unsure = readings.filter((r) => r.status === "cant_tell").length;
      setStatus(
        readings.length === 0
          ? "Done. I didn't find any fractions, powers or roots in this file."
          : `Done. I found ${readings.length} math ${readings.length === 1 ? "expression" : "expressions"}.` +
              (unsure ? ` ${unsure} ${unsure === 1 ? "needs" : "need"} your choice.` : ""),
      );
      setPhase({ kind: "results" });
      void pdf.cleanup();
    },
    [fail],
  );

  const onFile = useCallback(
    async (file: File | undefined | null) => {
      if (!file) return;
      const bytes = new Uint8Array(await file.arrayBuffer());
      await run(file.name, bytes);
    },
    [run],
  );

  const useSample = useCallback(async () => {
    try {
      const res = await fetch(SAMPLE_URL);
      if (!res.ok) throw new Error(String(res.status));
      await run(SAMPLE_NAME, new Uint8Array(await res.arrayBuffer()));
    } catch {
      fail("I couldn't load the New York page.", "Check your internet connection and try again.");
    }
  }, [run, fail]);

  const restyle = useCallback(
    async (next: FractionStyle) => {
      setStyle(next);
      styleRef.current = next;
      if (!doc) return;
      const id = ++runId.current;
      setReport(null);
      setFixError(null);
      setStatus("Changing how fractions are said.");
      setRestyling(true);
      try {
        const res = await readPdf(doc.bytes, doc.name, next);
        if (id !== runId.current) return;
        setDoc({ ...doc, readings: orderForReview(res.readings) });
        setPhase({ kind: "results" });
        setStatus(next === "teacher" ? "Done. Fractions are now said like “four fourths”." : "Done. Fractions are now said like “four over four”.");
      } catch (err) {
        if (id !== runId.current) return;
        console.error("restyle failed", err);
        fail("I couldn't change how fractions are said.", "Try choosing the file again.");
      } finally {
        if (id === runId.current) setRestyling(false);
      }
    },
    [doc, fail],
  );

  const answers = useCallback((): Record<string, string> => {
    if (!doc) return {};
    const out: Record<string, string> = {};
    for (const r of doc.readings) {
      if (r.status !== "cant_tell") continue;
      const c = choices[r.id];
      if (c?.kind === "guess" && r.speech) out[r.id] = r.speech;
      if (c?.kind === "typed" && c.text.trim()) out[r.id] = c.text.trim();
    }
    return out;
  }, [doc, choices]);

  const downloadPdf = useCallback(async () => {
    if (!doc) return;
    setBusy("pdf");
    setFixError(null);
    setStatus("Writing the fixed PDF.");
    try {
      const res = await fixPdf(doc.bytes, doc.readings, answers());
      setReport(res.report);
      download(res.bytes as BlobPart, "application/pdf", `${baseName(doc.name)} - read it over.pdf`);
      const n = res.report.formulas_written?.length ?? 0;
      setStatus(`Fixed PDF ready: ${n} ${n === 1 ? "expression" : "expressions"} tagged. Check your downloads.`);
    } catch (err) {
      console.error("fix failed", err);
      setFixError("I couldn't write the fixed PDF. Your original file is unchanged. The accessible web copy still works.");
    } finally {
      setBusy(null);
    }
  }, [doc, answers]);

  const downloadWeb = useCallback(() => {
    if (!doc) return;
    setBusy("web");
    const html = buildWebCopy(baseName(doc.name), doc.texts, doc.readings, answers());
    download(html, "text/html", `${baseName(doc.name)} - accessible copy.html`);
    setStatus("Accessible web copy ready. Check your downloads.");
    setBusy(null);
  }, [doc, answers]);

  const unsure = doc?.readings.filter((r) => r.status === "cant_tell") ?? [];
  const sure = doc?.readings.filter((r) => r.status === "ok") ?? [];

  return (
    <div className="mt-10">
      <p className="sr-only" role="status" aria-live="polite" data-testid="status">
        {status}
      </p>

      <section aria-labelledby="pick-heading">
        <h2 id="pick-heading" className="sr-only">
          Choose a worksheet
        </h2>
        <div
          className="drop flex flex-col items-start gap-5 p-6 sm:p-10"
          data-over={over}
          onDragOver={(e) => {
            e.preventDefault();
            setOver(true);
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setOver(false);
            void onFile(e.dataTransfer.files?.[0]);
          }}
        >
          <p className="font-display text-[clamp(1.6rem,3.4vw,2.5rem)] font-extrabold">Drop a worksheet PDF here</p>
          <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row">
            <button type="button" className="btn btn-cobalt" onClick={() => inputRef.current?.click()} data-testid="choose">
              Choose a PDF
            </button>
            <button type="button" className="btn btn-quiet" onClick={useSample} data-testid="sample">
              Use the New York page
            </button>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf,.pdf"
            className="sr-only"
            tabIndex={-1}
            aria-hidden="true"
            data-testid="file-input"
            onChange={(e) => {
              void onFile(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <p className="text-[0.98rem] text-[var(--ink-2)]" data-testid="privacy">
            Your file stays on this computer. The reader runs inside this browser tab.
          </p>
        </div>
      </section>

      <StylePicker style={style} disabled={phase.kind === "loading" || phase.kind === "reading" || busy !== null || restyling} onChange={restyle} />

      {phase.kind === "loading" && <LoadingPanel progress={phase.progress} />}
      {phase.kind === "reading" && (
        <div className="surface mt-8 p-6" data-testid="reading">
          <p className="text-[1.2rem] font-medium">Reading the math…</p>
        </div>
      )}
      {phase.kind === "error" && (
        <div ref={errorRef} tabIndex={-1} className="surface mt-8 p-6" data-testid="error">
          <h2 className="font-display text-[1.8rem] font-extrabold">{phase.message}</h2>
          {phase.hint && <p className="mt-2 text-[var(--ink-2)]">{phase.hint}</p>}
        </div>
      )}

      {phase.kind === "results" && doc && (
        <section aria-labelledby="results-heading" className="mt-12" data-testid="results">
          <h2 id="results-heading" ref={resultsRef} tabIndex={-1} className="font-display text-[clamp(1.9rem,4vw,3rem)] font-extrabold">
            {doc.readings.length === 0
              ? "I didn't find any fractions, powers or roots."
              : `I found ${doc.readings.length} math ${doc.readings.length === 1 ? "expression" : "expressions"}.`}
          </h2>
          <p className="mt-2 text-[var(--ink-2)]">{doc.name}</p>

          {unsure.length > 0 && (
            <div className="mt-8">
              <h3 className="font-display text-[1.6rem] font-extrabold">Can’t tell: {unsure.length === 1 ? "1 needs" : `${unsure.length} need`} you</h3>
              <p className="mt-1 max-w-[60ch] text-[var(--ink-2)]">I won’t guess. Pick what each one says, or leave it out and the file keeps its own text there.</p>
              <ol className="mt-4 flex flex-col gap-4">
                {unsure.map((r) => (
                  <UnsureRow key={r.id} r={r} crop={doc.crops[r.id]} choice={choices[r.id]} onChoose={(c) => setChoices((m) => ({ ...m, [r.id]: c }))} />
                ))}
              </ol>
            </div>
          )}

          {sure.length > 0 && (
            <div className="mt-10">
              <h3 className="font-display text-[1.6rem] font-extrabold">Ready to read aloud</h3>
              <ol className="mt-4 flex flex-col gap-3">
                {sure.map((r) => (
                  <SureRow key={r.id} r={r} crop={doc.crops[r.id]} />
                ))}
              </ol>
            </div>
          )}

          {doc.readings.length > 0 && (
            <div className="mt-10 flex flex-col gap-3 sm:flex-row">
              <button type="button" className="btn btn-cobalt" onClick={downloadPdf} disabled={busy !== null || restyling} data-testid="download-pdf">
                {busy === "pdf" ? "Writing the PDF…" : "Download fixed PDF"}
              </button>
              <button type="button" className="btn btn-ink" onClick={downloadWeb} disabled={busy !== null || restyling} data-testid="download-web">
                Accessible web copy
              </button>
            </div>
          )}
          {fixError && (
            <p role="alert" className="mt-4 max-w-[60ch] font-medium text-[var(--ink)]" data-testid="fix-error">
              {fixError}
            </p>
          )}
          {report && <ReportNote report={report} />}
        </section>
      )}
    </div>
  );
}

const STYLES: { value: FractionStyle; label: string; note: string }[] = [
  { value: "teacher", label: "Say “four fourths”", note: "the way a teacher says it" },
  { value: "over", label: "Say “four over four”", note: "the way Massachusetts writes its tests" },
];

function StylePicker({ style, disabled, onChange }: { style: FractionStyle; disabled: boolean; onChange: (s: FractionStyle) => void }) {
  return (
    <fieldset className="mt-6" disabled={disabled} data-testid="style-picker">
      <legend className="text-[1.05rem] font-medium">How should fractions be said?</legend>
      <div className="mt-2 flex flex-col gap-1 sm:flex-row sm:gap-6">
        {STYLES.map((s) => (
          <label key={s.value} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[8px] px-3 py-2 hover:bg-[var(--paper-3)]">
            <input
              type="radio"
              name="fraction-style"
              value={s.value}
              checked={style === s.value}
              onChange={() => onChange(s.value)}
              className="size-5 accent-[var(--cobalt)]"
              data-testid={`style-${s.value}`}
            />
            <span>
              {s.label}<span className="text-[var(--ink-2)]">{` (${s.note})`}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function LoadingPanel({ progress }: { progress: Progress | null }) {
  const step = progress?.step ?? 0;
  const total = progress?.total ?? 3;
  return (
    <div className="surface mt-8 p-6" data-testid="loading">
      <p className="text-[1.2rem] font-medium" id="load-label">
        {progress ? `Step ${step} of ${total}: ${progress.label}` : "Starting the math reader"}
      </p>
      <div
        className="progress-track mt-4"
        role="progressbar"
        aria-labelledby="load-label"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={step}
        aria-valuetext={progress ? `Step ${step} of ${total}` : "Starting"}
      >
        <div className="progress-fill" style={{ transform: `scaleX(${Math.max(0.04, step / total)})` }} />
      </div>
      <p className="mt-3 text-[0.98rem] text-[var(--ink-2)]">The first time takes a little while: the reader is downloaded once, then it runs here.</p>
    </div>
  );
}

function Crop({ src }: { src?: string }) {
  if (!src) return <div className="crop h-16 w-20" aria-hidden="true" />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt="" className="crop h-20 w-auto max-w-[9rem] object-contain p-1.5" />;
}

function SpokenMath({ r }: { r: Reading }) {
  const mml = safeMathml(r.mathml);
  return (
    <>
      <span className="text-[1.3rem] font-medium">“{r.speech}”</span>
      {mml && <span className="ml-3 text-[1.5rem] text-[var(--ink-2)]" aria-hidden="true" dangerouslySetInnerHTML={{ __html: mml }} />}
    </>
  );
}

function SureRow({ r, crop }: { r: Reading; crop?: string }) {
  return (
    <li className="surface flex items-center gap-5 p-4" data-testid="row-ok">
      <Crop src={crop} />
      <div>
        <p className="text-[0.95rem] text-[var(--ink-2)]">Page {r.page} · will be read as</p>
        <p>
          <SpokenMath r={r} />
        </p>
      </div>
    </li>
  );
}

function UnsureRow({ r, crop, choice, onChoose }: { r: Reading; crop?: string; choice?: Choice; onChoose: (c: Choice) => void }) {
  const name = `choice-${r.id}`;
  const typed = choice?.kind === "typed" ? choice.text : "";
  return (
    <li className="surface p-4 sm:p-5" data-testid="row-unsure">
      <fieldset>
        <legend className="flex items-center gap-5">
          <Crop src={crop} />
          <span>
            <span className="block text-[0.95rem] text-[var(--ink-2)]">Page {r.page}</span>
            <span className="block text-[1.1rem]">{whyText(r)}</span>
          </span>
        </legend>
        <div className="mt-4 flex flex-col gap-2">
          {r.speech && (
            <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[8px] px-3 py-2 hover:bg-[var(--paper-3)]">
              <input type="radio" name={name} checked={choice?.kind === "guess"} onChange={() => onChoose({ kind: "guess" })} className="size-5 accent-[var(--cobalt)]" />
              <span>Say “{r.speech}”</span>
            </label>
          )}
          <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[8px] px-3 py-2 hover:bg-[var(--paper-3)]">
            <input type="radio" name={name} checked={choice?.kind === "typed"} onChange={() => onChoose({ kind: "typed", text: typed })} className="size-5 accent-[var(--cobalt)]" />
            <span>Type what it says</span>
          </label>
          {choice?.kind === "typed" && (
            <input
              type="text"
              aria-label="What this expression says, in words"
              className="ml-11 min-h-11 max-w-md rounded-[8px] bg-white px-3 text-[1rem] shadow-[inset_0_0_0_2px_var(--ink-2)]"
              value={typed}
              placeholder="for example: seven fourths"
              onChange={(e) => onChoose({ kind: "typed", text: e.target.value })}
            />
          )}
          <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[8px] px-3 py-2 hover:bg-[var(--paper-3)]">
            <input type="radio" name={name} checked={choice?.kind === "skip" || !choice} onChange={() => onChoose({ kind: "skip" })} className="size-5 accent-[var(--cobalt)]" />
            <span>Leave it out</span>
          </label>
        </div>
      </fieldset>
    </li>
  );
}

function ReportNote({ report }: { report: FixReport }) {
  const skipped = report.formulas_skipped ?? [];
  const tagged = report.pages_already_tagged ?? [];
  if (!skipped.length && !tagged.length) return null;
  return (
    <div className="mt-6 max-w-[64ch] text-[var(--ink-2)]" data-testid="report-note">
      {tagged.length > 0 && (
        <p>
          {tagged.length === 1 ? `Page ${tagged[0]} already had` : `Pages ${tagged.join(", ")} already had`} accessibility tags, so this version left{" "}
          {tagged.length === 1 ? "it" : "them"} alone.
        </p>
      )}
      {skipped.length > 0 && <p>{skipped.length === 1 ? "1 expression was" : `${skipped.length} expressions were`} left as they were.</p>}
    </div>
  );
}
