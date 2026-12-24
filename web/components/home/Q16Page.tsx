import type { ReactNode } from "react";
import { CROP_H, CROP_W, FOUND, MARKS, pct } from "@/lib/q16-scene";

interface Props {
  /** "sprites": blank page + one element per mark, so the marks can move. "page": the crop as printed. */
  variant?: "page" | "sprites";
  /** Show the words the engine wrote beside each fraction. */
  labels?: boolean;
  /** Which fraction is being spoken right now (0 = four fourths, 1 to 4 = choices), or -1. */
  lit?: number;
  className?: string;
  children?: ReactNode;
}

/** The real Question 16, cut from the released PDF. Everything inside is placed in % of the crop, so it scales. */
export function Q16Page({ variant = "page", labels = false, lit = -1, className = "", children }: Props) {
  return (
    <div className={`q16 ${className}`} style={{ aspectRatio: `${CROP_W} / ${CROP_H}` }} aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img className="q16-full" src="/q16/page.webp" alt="" width={CROP_W} height={CROP_H} loading="lazy" decoding="async" />
      {variant === "sprites" && (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img className="q16-blank" src="/q16/bars.webp" alt="" width={CROP_W} height={CROP_H} loading="lazy" decoding="async" />
          {MARKS.map((m) => (
            <span
              key={m.id}
              className="q16-mark"
              data-mark={m.id}
              style={{
                left: pct(m.box[0], CROP_W),
                top: pct(m.box[1], CROP_H),
                width: pct(m.box[2] - m.box[0], CROP_W),
                height: pct(m.box[3] - m.box[1], CROP_H),
                maskImage: `url(/q16/${m.id}.png)`,
                WebkitMaskImage: `url(/q16/${m.id}.png)`,
              }}
            />
          ))}
        </>
      )}
      {labels &&
        FOUND.map((f, i) => (
          <span
            key={f.words + f.box[1]}
            className={`q16-label q16-label-${f.label.align}`}
            data-label
            data-on={lit === i}
            style={{ left: pct(f.label.x, CROP_W), top: pct(f.label.y, CROP_H) }}
          >
            {f.words}
          </span>
        ))}
      {children}
    </div>
  );
}
