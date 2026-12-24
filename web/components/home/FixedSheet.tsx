"use client";
import { ASKED, BARS, CHOICES, ORDER, PAGE_H, PAGE_W, UNIT } from "@/lib/q16-order";
import "./fixed-sheet.css";

/** How much of the page the sheet shows, in points (matches .fs in fixed-sheet.css). */
const SHOWN_H = 500;

/** Page 9 after the fix: the same page, its five fractions in cobalt with their words beside them. */
export function FixedSheet({ className = "" }: { className?: string }) {
  const at = (x: number, y: number) => ({ left: `${(x / PAGE_W) * 100}%`, top: `${(y / SHOWN_H) * 100}%` });
  return (
    <div className={`fs ${className}`} aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/q16/page9.webp" alt="" width={2448} height={3168} loading="lazy" decoding="async" />
      <svg viewBox={`0 0 ${PAGE_W * UNIT} ${PAGE_H * UNIT}`}>
        {ORDER.map((m) => <path key={m.id} d={m.d} fillRule="evenodd" className={m.group >= 0 ? "is-math" : ""} />)}
        {BARS.map((b) => <rect key={b[1]} x={b[0] * UNIT} y={b[1] * UNIT} width={(b[2] - b[0]) * UNIT} height={(b[3] - b[1]) * UNIT} className="is-math" />)}
      </svg>
      <span className="is-under" style={at(ASKED.x, ASKED.y)}>{ASKED.words}</span>
      {CHOICES.map((c) => <span key={c.words} style={at(c.x, c.y)}>{c.words}</span>)}
    </div>
  );
}
