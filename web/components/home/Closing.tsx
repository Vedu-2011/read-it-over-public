"use client";
import Link from "next/link";
import { useRef } from "react";
import { useTone } from "@/lib/motion/useTone";
import { FixedSheet } from "./FixedSheet";

/** The end: the fixed page, one line and one action. A PDF dropped anywhere on the page opens in the fixer (PdfDrop).
 *  Nothing slides here, so any still of it is the finished picture. The link plays the cobalt wipe into /fix. */
export function Closing() {
  const root = useRef<HTMLElement>(null);
  useTone(root, "flat");

  return (
    <section ref={root} className="cl" aria-labelledby="cl-title">
      <div className="cl-back" aria-hidden="true"><FixedSheet className="cl-sheet" /></div>
      <h2 id="cl-title" className="cl-h">
        <span className="cl-l1">Your worksheet</span> <span className="cl-l2">is <span className="cl-next">next.</span></span>
      </h2>
      <div className="cl-do">
        <Link href="/fix/" className="cl-cta" data-testid="fix-cta">Bring your own worksheet</Link>
        <p className="cl-drop">or drop a PDF anywhere on this page</p>
      </div>
    </section>
  );
}
