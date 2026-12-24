"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { PageRead } from "./reading";

/** math = every piece I found on the page is read; needs = I can't tell at least one; the rest = check by hand.
    unread = spots with no letters in them */
export type MarkKind = "waiting" | "math" | "needs" | "picture" | "failed" | "unread" | "none";
export interface PageMark {
  page: number;
  kind: MarkKind;
  /** how many pieces of math the kind is about */
  n: number;
  /** spots I can't read there */
  unread?: number;
}

/** One mark for each page of the file: what I did there, and whether a person is needed. */
export function pageMarks(pages: (PageRead | null)[], count: number, answers: Record<string, string>): PageMark[] {
  return Array.from({ length: count }, (_, i) => {
    const p = pages[i];
    const unread = p?.facts.unread.length;
    const at = (kind: MarkKind, n = 0): PageMark => ({ page: i + 1, kind, n, ...(unread ? { unread } : {}) });
    if (!p) return at("waiting");
    if (p.failed) return at("failed");
    const open = p.readings.filter((r) => r.status !== "ok" && !answers[r.id]).length;
    if (open) return at("needs", open);
    if (unread) return at("unread", p.readings.length);
    if (p.readings.length) return at("math", p.readings.length);
    return at(p.facts.picture ? "picture" : "none");
  });
}

const pieces = (n: number) => `${n} ${n === 1 ? "piece" : "pieces"} of math`;
export function markLabel(m: PageMark): string {
  const say: Record<MarkKind, string> = {
    waiting: "not read yet",
    math: `${pieces(m.n)} read`,
    needs: `can't tell ${pieces(m.n)}`,
    picture: "a picture, check by hand",
    failed: "I could not read it, check by hand",
    unread: m.n ? `${pieces(m.n)} read` : "no math I could read",
    none: "no math found",
  };
  return `Page ${m.page}, ${say[m.kind]}${m.unread ? `, ${m.unread} ${m.unread === 1 ? "spot" : "spots"} I can't read` : ""}`;
}

const JUMP_STOPS_PX = 140; // a jump stops a page 120 px down, so on a very short screen the line must be lower than that
/** The page the teacher is looking at: the last one that starts in the top third of the screen. */
export function pageInView(): number {
  const line = Math.max(window.innerHeight * 0.3, JUMP_STOPS_PX);
  let n = 1;
  for (const el of document.querySelectorAll<HTMLElement>(".pl-leaf")) {
    if (el.getBoundingClientRect().top > line) break;
    n = Number(el.dataset.leaf);
  }
  return n;
}

function usePageInView(): number {
  const [page, setPage] = useState(1);
  useEffect(() => {
    let frame = 0;
    const look = () => {
      frame = 0;
      setPage(pageInView());
    };
    const ask = () => {
      if (!frame) frame = requestAnimationFrame(look);
    };
    ask();
    window.addEventListener("scroll", ask, { passive: true });
    window.addEventListener("resize", ask);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", ask);
      window.removeEventListener("resize", ask);
    };
  }, []);
  return page;
}

const KEY: [MarkKind, string][] = [
  ["math", "Math read"],
  ["needs", "Can't tell"],
  ["picture", "Check by hand"],
  ["none", "None found"],
];

interface PageMapProps {
  marks: PageMark[];
  onPick: (page: number) => void;
  testId: string;
  /** the page I am on takes the keyboard as soon as the map shows (the phone panel) */
  focusOnOpen?: boolean;
}

/** The whole file at a glance, one mark per page. One stop for the Tab key; arrows move between pages. */
export function PageMap({ marks, onPick, testId, focusOnOpen }: PageMapProps) {
  const here = usePageInView();
  const [at, setAt] = useState<number | null>(null); // where the arrows are, while the keyboard is in the map
  const list = useRef<HTMLDivElement>(null);
  const stop = Math.min(at ?? here, marks.length);

  const go = useCallback((page: number) => list.current?.querySelector<HTMLButtonElement>(`[data-mark="${page}"]`)?.focus(), []);
  useEffect(() => {
    if (focusOnOpen) go(pageInView());
  }, [focusOnOpen, go]);
  // a long file scrolls inside the map: keep the page I am on in sight, without moving the page itself
  useEffect(() => {
    const box = list.current;
    const el = box?.querySelector<HTMLElement>(`[data-mark="${here}"]`);
    if (!box || !el || box.scrollHeight <= box.clientHeight) return;
    if (el.offsetTop < box.scrollTop || el.offsetTop + el.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = el.offsetTop - box.clientHeight / 2;
  }, [here]);

  const onKey = (ev: React.KeyboardEvent) => {
    const all = [...(list.current?.children ?? [])] as HTMLElement[];
    const across = Math.max(1, all.filter((el) => el.offsetTop === all[0].offsetTop).length);
    const last = marks.length;
    const to = { ArrowLeft: stop - 1, ArrowRight: stop + 1, ArrowUp: stop - across, ArrowDown: stop + across, Home: 1, End: last }[ev.key];
    if (to === undefined) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (to >= 1 && to <= last) go(to);
  };

  const key = KEY.filter(([kind]) => marks.some((m) => m.kind === kind || (kind === "picture" && (m.kind === "failed" || m.kind === "unread"))));
  return (
    <div className="pl-map" data-testid={testId}>
      <div ref={list} className="pl-map-marks" role="toolbar" aria-label="Pages in this file" onKeyDown={onKey} onBlur={(ev) => !ev.currentTarget.contains(ev.relatedTarget) && setAt(null)}>
        {marks.map((m) => (
          <button
            key={m.page}
            type="button"
            className="pl-map-mark"
            data-mark={m.page}
            data-kind={m.kind}
            aria-label={markLabel(m)}
            aria-current={m.page === here || undefined}
            tabIndex={m.page === stop ? 0 : -1}
            onFocus={() => setAt(m.page)}
            onClick={() => onPick(m.page)}
          >
            {m.page}
            {m.kind === "needs" && <span aria-hidden="true">?</span>}
          </button>
        ))}
      </div>
      {key.length > 0 && (
        <p className="pl-map-key" aria-hidden="true">
          {key.map(([kind, words]) => (
            <span key={kind}>
              <i data-kind={kind} />
              {words}
            </span>
          ))}
        </p>
      )}
    </div>
  );
}

/** Phone: the map opens above the play bar and closes once a page is picked. */
export function PagesButton({ marks, onPick }: Pick<PageMapProps, "marks" | "onPick">) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (ev: PointerEvent) => !box.current?.contains(ev.target as Node) && setOpen(false);
    const esc = (ev: KeyboardEvent) => {
      if (ev.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const unsure = marks.filter((m) => m.kind === "needs").length;
  return (
    <div ref={box} className="pl-map-dock" onBlur={(ev) => ev.relatedTarget && !ev.currentTarget.contains(ev.relatedTarget) && setOpen(false)}>
      {open && (
        <div className="pl-map-panel" id="pl-map-panel">
          <PageMap
            marks={marks}
            onPick={(page) => {
              setOpen(false);
              onPick(page);
            }}
            testId="map-dock"
            focusOnOpen
          />
        </div>
      )}
      <button
        ref={button}
        type="button"
        className="pl-map-open"
        aria-expanded={open}
        aria-controls={open ? "pl-map-panel" : undefined}
        aria-label={unsure ? `Pages, ${unsure} with math I can't tell` : "Pages"}
        onClick={() => setOpen((o) => !o)}
        data-testid="open-map"
      >
        <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
          <path d="M4 3h6v8H4zM14 3h6v8h-6zM4 14h6v7H4zM14 14h6v7h-6z" fill="currentColor" />
        </svg>
        <span>Pages</span>
      </button>
    </div>
  );
}
