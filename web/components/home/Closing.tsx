import Link from "next/link";

/** The end: one line, one action. The link plays the site's cobalt wipe into /fix. */
export function Closing() {
  return (
    <section className="cl" aria-labelledby="cl-title">
      <h2 id="cl-title" className="cl-h">
        Your worksheet is <span className="cl-next">next.</span>
      </h2>
      <Link href="/fix/" className="cl-cta" data-testid="fix-cta">
        Bring your own worksheet
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
          <path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </Link>
    </section>
  );
}
