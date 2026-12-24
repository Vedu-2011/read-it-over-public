"use client";
import { ButtonIcon } from "@/components/Icon";
import { CANT_YET, STAYS, TAGGED_KEEP } from "./copy";
import { Preview } from "./Preview";
import { Steps } from "./Steps";

export type Opening = "sample" | "file" | null;

export interface HeroProps {
  /** open the computer's own file window */
  onChoose: () => void;
  onSample: () => void;
  /** the visitor moved toward the tool: start loading the reader */
  onIntent: () => void;
  dragging: boolean;
  /** what was just asked for and is still on its way */
  opening: Opening;
}

/** The first screen is the tool itself: a place for the PDF, a sample that plays at once, and one real result. */
export function Hero({ onChoose, onSample, onIntent, dragging, opening }: HeroProps) {
  return (
    <section className="pl-hero" aria-labelledby="pl-title" data-testid="hero" onPointerMove={onIntent} onTouchStart={onIntent}>
      <div className="pl-intro">
        <h1 id="pl-title">
          Fix the math in a worksheet PDF
        </h1>
        <p>For teachers whose students use screen readers: it writes the math it can read into the PDF as words.</p>
      </div>
      <Steps at={1} />
      <div className="pl-tool">
        <div className="pl-well" data-over={dragging || undefined} data-testid="drop-area">
          <p className="pl-well-say">{dragging ? "Let go to read it" : opening === "file" ? "Opening your PDF…" : "Drop a worksheet PDF here"} <span className="pl-well-size" data-testid="drop-size">up to 25 MB</span></p>
          <div className="pl-well-actions">
            <button
              type="button"
              className="btn pl-go"
              onClick={() => {
                onIntent();
                onChoose();
              }}
              onFocus={onIntent}
              data-early="choose"
              data-testid="choose"
            >
              Choose a PDF <ButtonIcon name="up" />
            </button>
            <button type="button" className="btn light pl-go pl-go-sample" onClick={onSample} onPointerEnter={onIntent} onFocus={onIntent} data-early="sample" data-opening={opening === "sample" || undefined} data-testid="sample">
              <span className="pl-idle">
                Try New York’s 2023 Grade 3 test page<span className="sr-only">, plays out loud</span>
              </span>
              <span className="pl-opening">Opening the New York page…</span>
              <ButtonIcon name="play" />
            </button>
          </div>
        </div>
        <Preview />
        <p className="pl-limits" data-testid="limits">
          {STAYS} {CANT_YET} {TAGGED_KEEP}
        </p>
      </div>
    </section>
  );
}
