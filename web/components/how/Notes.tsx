"use client";
import { type ReactNode, useEffect, useRef } from "react";
import { useTone } from "@/lib/motion/useTone";

/** One line of the notes: a big question, a short answer beside it, and the whole story when it is opened. */
export function Note({ id, title, short, open, children }: { id: string; title: string; short?: string; open?: boolean; children: ReactNode }) {
  return (
    <details id={id} className="note" open={open}>
      <summary>
        <h3>{title}</h3>
        {short && <span className="note-short tnum">{short}</span>}
      </summary>
      <div className="note-body">{children}</div>
    </details>
  );
}

/** The end of /how: everything that is not a scene, as one full-width list. A link to a note opens it. */
export function Notes({ children }: { children: ReactNode }) {
  const root = useRef<HTMLElement>(null);
  useTone(root, "flat");
  useEffect(() => {
    const openLinked = () => {
      const id = decodeURIComponent(window.location.hash.slice(1));
      const note = id ? document.getElementById(id) : null;
      if (!(note instanceof HTMLDetailsElement) || !root.current?.contains(note)) return;
      note.open = true;
      note.scrollIntoView();
    };
    openLinked();
    window.addEventListener("hashchange", openLinked);
    return () => window.removeEventListener("hashchange", openLinked);
  }, []);
  return (
    <section ref={root} id="notes" className="how-notes" aria-labelledby="notes-h">
      <h2 id="notes-h" className="how-h2">Notes</h2>
      {children}
    </section>
  );
}
