"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { isPdf, leaveFile } from "@/lib/handoff";

const NOTE_MS = 4500;
const hasFiles = (e: DragEvent) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");

/** Last screen: bring your own PDF. It can be chosen here, or dropped anywhere on the home page. */
export function TryYourOwn() {
  const router = useRouter();
  const picker = useRef<HTMLInputElement>(null);
  const depth = useRef(0);
  const [over, setOver] = useState(false);
  const [note, setNote] = useState("");

  const open = useCallback((files: File[]) => {
    const pdfs = files.filter(isPdf);
    if (pdfs.length !== 1) {
      setNote(pdfs.length ? "One worksheet at a time. Drop a single PDF." : "That file isn’t a PDF. Drop a worksheet saved as a PDF.");
      return;
    }
    leaveFile(pdfs[0]);
    router.push("/fix/");
  }, [router]);

  useEffect(() => {
    if (!note) return;
    const timer = setTimeout(() => setNote(""), NOTE_MS);
    return () => clearTimeout(timer);
  }, [note]);

  useEffect(() => {
    const enter = (e: DragEvent) => { if (hasFiles(e)) { depth.current += 1; setOver(true); } };
    const leave = (e: DragEvent) => { if (hasFiles(e)) { depth.current = Math.max(0, depth.current - 1); if (!depth.current) setOver(false); } };
    const hold = (e: DragEvent) => { if (hasFiles(e)) e.preventDefault(); };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth.current = 0;
      setOver(false);
      open([...(e.dataTransfer?.files ?? [])]);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("dragover", hold);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("dragover", hold);
      window.removeEventListener("drop", drop);
    };
  }, [open]);

  const say = over ? "Drop it anywhere." : note;
  return (
    <section className="try" aria-labelledby="try-title">
      <h2 id="try-title">Try your own worksheet.</h2>
      <div className="try-drop mid" data-over={over}>
        <button type="button" className="go" data-testid="choose-own" onClick={() => picker.current?.click()}>Choose a PDF</button>
        <span>or drop it here</span>
        <input ref={picker} type="file" accept="application/pdf,.pdf" hidden data-testid="own-input" onChange={(e) => { open([...(e.target.files ?? [])]); e.target.value = ""; }} />
      </div>
      <p className="try-proof" data-testid="proof">
        I measured 74 state math test PDFs. I found math words for a screen reader in only 24. <Link href="/how/#survey">Source</Link>
      </p>
      <p className="note" role="status" data-on={say !== ""}>{say}</p>
    </section>
  );
}
