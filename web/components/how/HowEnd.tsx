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
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img className="how-end-clay" src="/depth/two.webp" alt="" width={1000} height={1000} loading="lazy" decoding="async" />
      <h2 id="how-end-h">
        <span>Now hand it</span> <span>yours.</span>
      </h2>
      <Link href="/fix/" className="how-end-go">
        Bring your own worksheet
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
          <path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </Link>
      <p className="how-end-more">
        <a href="#extension">Or add it to Chrome</a>
        {REPO_URL && <a href={REPO_URL}>See all the code</a>}
      </p>
    </section>
  );
}
