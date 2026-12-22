// The signature move. Purely visual (aria-hidden): screen readers get the MathML next to it instead.
export type SnapState = "stacked" | "flat";
export type SnapTone = "page" | "today" | "fixed";

export function FractionSnap({ state, tone, n = "4", d = "4" }: { state: SnapState; tone: SnapTone; n?: string; d?: string }) {
  return (
    <span className="snap" data-state={state} data-tone={tone} aria-hidden="true" data-testid="snap">
      <span className="top">{n}</span>
      <span className="bar" />
      <span className="q">?</span>
      <span className="bot">{d}</span>
    </span>
  );
}
