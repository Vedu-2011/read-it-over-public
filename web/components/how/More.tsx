/** The longer story behind one short line. It stays in the page, so search, tests and screen readers can still reach it. */
export function More({ about, children }: { about: string; children: React.ReactNode }) {
  return (
    <details className="more">
      <summary>
        More detail<span className="sr-only">: {about}</span>
      </summary>
      <div className="more-body">{children}</div>
    </details>
  );
}
