"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ButtonIcon } from "@/components/Icon";
import { isPdf, leaveFile } from "@/lib/handoff";

/** The count behind this is on /how/#survey. */
const MEASURED = 74;
const HAVE_WORDS = 24;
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
  const choose = () => picker.current?.click();
  return (
    <section className="own wrap" id="own" tabIndex={-1} aria-labelledby="own-title">
      <h2 id="own-title" className="h2">Try your own worksheet.</h2>
      <div className="two">
        {/* the whole card takes a click; the button inside it is the one for the keyboard, and its press lands here too */}
        <div className="card drop" data-over={over} onClick={choose}>
          <p><span className="by-mouse">Drop a PDF here. </span>It never leaves your computer.</p>
          <button type="button" className="btn" data-testid="choose-own">
            Choose a PDF <ButtonIcon name="up" />
          </button>
          <div className="sheets" aria-hidden="true">
            <span><i /><i /></span>
            <span><i /><i style={{ width: "70%" }} /><i className="m" /><i /><i className="m" style={{ width: "50%" }} /></span>
          </div>
        </div>
        <div className="card white stat" data-testid="proof">
          <p className="n">{HAVE_WORDS} <span>of {MEASURED}</span></p>
          <div className="dots" aria-hidden="true">{Array.from({ length: MEASURED }, (_, i) => <i key={i} className={i < HAVE_WORDS ? "y" : undefined} />)}</div>
          <p>I measured {MEASURED} state math test PDFs. I found math words for a screen reader in only {HAVE_WORDS}. <Link href="/how/#survey">Source</Link></p>
        </div>
      </div>
      <input ref={picker} type="file" accept="application/pdf,.pdf" hidden data-testid="own-input" onChange={(e) => { open([...(e.target.files ?? [])]); e.target.value = ""; }} />
      <p className="note" role="status" data-on={say !== ""}>{say}</p>
    </section>
  );
}
