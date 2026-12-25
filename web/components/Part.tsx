import type { ReactNode } from "react";

/** One part of a page of plain lines: its name on the left, the lines on the right (app/how/how.css). `big` is a part with a screen of its own. */
export function Part({ id, title, testId, big, children }: { id: string; title: ReactNode; testId?: string; big?: boolean; children: ReactNode }) {
  return (
    <section id={id} className={big ? "part big wrap" : "part wrap"} aria-labelledby={`${id}-h`} data-testid={testId}>
      <h2 id={`${id}-h`} className={big ? "h2" : undefined}>{title}</h2>
      <div className="part-say">{children}</div>
    </section>
  );
}
