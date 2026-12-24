"use client";
import Link from "next/link";
import { useRef } from "react";
import { REPO_URL } from "@/lib/links";
import { useTone } from "@/lib/motion/useTone";

/** The last screen of /how: one line, one button. */
export function HowEnd() {
  const ref = useRef<HTMLElement>(null);
  useTone(ref, "flat");
  return (
    <section ref={ref} className="how-end" aria-labelledby="how-end-h">
      <h2 id="how-end-h">
        <span>Now hand it</span> <span>yours.</span>
      </h2>
      <Link href="/fix/" className="how-end-go">Bring your own worksheet</Link>
      <p className="how-end-more">
        <a href="#extension">Or add it to Chrome</a>
        {REPO_URL && <a href={REPO_URL}>See all the code</a>}
      </p>
    </section>
  );
}
