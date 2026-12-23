"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { isPdf, leaveFile } from "@/lib/handoff";

const NOTE_MS = 4500;
const hasFiles = (e: DragEvent) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");

/** Drop a PDF anywhere on the home page and it opens in the fixer. */
export function PdfDrop() {
  const router = useRouter();
  const [over, setOver] = useState(false);
  const [note, setNote] = useState("");
  const depth = useRef(0);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const enter = (e: DragEvent) => { if (hasFiles(e)) { depth.current += 1; setOver(true); } };
    const leave = (e: DragEvent) => { if (hasFiles(e)) { depth.current = Math.max(0, depth.current - 1); if (!depth.current) setOver(false); } };
    const hold = (e: DragEvent) => { if (hasFiles(e)) e.preventDefault(); };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth.current = 0;
      setOver(false);
      const pdfs = [...(e.dataTransfer?.files ?? [])].filter(isPdf);
      if (pdfs.length !== 1) {
        setNote(pdfs.length ? "One worksheet at a time. Drop a single PDF." : "That file isn’t a PDF. Drop a worksheet saved as a PDF.");
        clearTimeout(timer);
        timer = setTimeout(() => setNote(""), NOTE_MS);
        return;
      }
      leaveFile(pdfs[0]);
      router.push("/fix/");
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("dragover", hold);
    window.addEventListener("drop", drop);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("dragover", hold);
      window.removeEventListener("drop", drop);
    };
  }, [router]);

  return (
    <>
      <div className="pd" data-over={over} aria-hidden="true"><p>Drop it anywhere.</p></div>
      <p className="pd-note" role="status" data-on={note !== ""}>{note}</p>
    </>
  );
}
