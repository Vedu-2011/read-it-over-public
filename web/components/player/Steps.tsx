const STEPS = ["Add a PDF", "Check", "Download"] as const;

/** Where you are: 1 no file yet, 2 a page is open, 3 at the downloads. */
export function Steps({ at }: { at: 1 | 2 | 3 }) {
  return (
    <ol className="pl-steps" aria-label="Steps" data-testid="steps">
      {STEPS.map((name, i) => (
        <li key={name} aria-current={at === i + 1 ? "step" : undefined} data-done={at > i + 1 || undefined}>
          <span className="pl-step-n tnum" aria-hidden="true">
            {i + 1}
          </span>
          {name}
        </li>
      ))}
    </ol>
  );
}
