"use client";
// The layer a teacher points on: drag a box, tap once, or move it with the arrow keys. It lies over the drawn page.
import { useRef, useState } from "react";
import { boxStyle, type PageInfo } from "./pages";
import { keySpot, shiftSpot, spotAt, tidySpot, type Spot } from "./add";

/** Less than this is a tap, not a drag. */
const DRAG_PX = 6;
const CORNERS = ["nw", "ne", "sw", "se"] as const;
type Corner = (typeof CORNERS)[number];

export interface AddBoxProps {
  info: PageInfo;
  /** the box on this page, or null while it is on another page or nowhere */
  spot: Spot | null;
  /** spots I can't read: a tap on one takes all of it */
  known: Spot[];
  onSpot: (page: number, spot: Spot) => void;
  /** Enter on the box: on to the words */
  onDone: () => void;
}

type Hold = { x: number; y: number; from: Spot | null; corner?: Corner; moved: boolean };

function pull(s: Spot, corner: Corner, dx: number, dy: number): Spot {
  const [w, n] = [corner.includes("w"), corner.includes("n")];
  return [s[0] + (w ? dx : 0), s[1] + (n ? dy : 0), s[2] + (w ? 0 : dx), s[3] + (n ? 0 : dy)];
}

export function AddBox({ info, spot, known, onSpot, onDone }: AddBoxProps) {
  const layer = useRef<HTMLDivElement>(null);
  const hold = useRef<Hold | null>(null);
  const [draft, drawDraft] = useState<Spot | null>(null);
  const drawn = useRef<Spot | null>(null); // the same box, never one step behind when the finger lifts
  const setDraft = (s: Spot | null) => {
    drawn.current = s;
    drawDraft(s);
  };
  const shown = draft ?? spot;

  const at = (e: React.PointerEvent) => {
    const r = layer.current!.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * info.w, y: ((e.clientY - r.top) / r.height) * info.h, px: r.width / info.w };
  };
  /** `from` = the box being moved or sized; null = a new box is being drawn */
  const down = (e: React.PointerEvent, from: Spot | null, corner?: Corner) => {
    if (!e.isPrimary || e.button > 0) return;
    e.stopPropagation();
    layer.current!.setPointerCapture(e.pointerId);
    hold.current = { ...at(e), from, corner, moved: false };
  };
  const move = (e: React.PointerEvent) => {
    const h = hold.current;
    if (!h) return;
    const { x, y, px } = at(e);
    const [dx, dy] = [x - h.x, y - h.y];
    if (!h.moved && Math.hypot(dx, dy) * px < DRAG_PX) return;
    h.moved = true;
    if (!h.from) return setDraft(tidySpot(info, [h.x, h.y, x, y]));
    setDraft(h.corner ? tidySpot(info, pull(h.from, h.corner, dx, dy)) : shiftSpot(info, h.from, dx, dy));
  };
  const up = () => {
    const h = hold.current;
    hold.current = null;
    if (!h) return;
    if (h.moved && drawn.current) onSpot(info.n, drawn.current);
    else if (!h.from) onSpot(info.n, known.find((k) => h.x >= k[0] && h.x <= k[2] && h.y >= k[1] && h.y <= k[3]) ?? spotAt(info, h.x, h.y));
    setDraft(null);
  };
  /** the browser took the finger to scroll the page */
  const cancel = () => {
    hold.current = null;
    setDraft(null);
  };
  const box = shown && boxStyle({ left: (shown[0] / info.w) * 100, top: (shown[1] / info.h) * 100, width: ((shown[2] - shown[0]) / info.w) * 100, height: ((shown[3] - shown[1]) / info.h) * 100 });

  return (
    <div ref={layer} className="pl-add-layer" onPointerDown={(e) => down(e, null)} onPointerMove={move} onPointerUp={up} onPointerCancel={cancel} data-testid="add-layer" data-page={info.n}>
      {box && (
        <div
          className="pl-add-box"
          style={box}
          role="application"
          tabIndex={0}
          aria-label={`Box on page ${info.n}. Arrow keys move it. Shift and arrow keys change its size. Enter goes to the words.`}
          onPointerDown={(e) => down(e, shown)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              return onDone();
            }
            const next = shown && !e.metaKey && !e.ctrlKey && !e.altKey && keySpot(info, shown, e.key, e.shiftKey);
            if (!next) return;
            e.preventDefault();
            onSpot(info.n, next);
            e.currentTarget.scrollIntoView({ block: "nearest" });
          }}
          data-testid="add-box"
        >
          {CORNERS.map((c) => (
            <span key={c} className="pl-add-corner" data-corner={c} onPointerDown={(e) => down(e, shown, c)} aria-hidden="true" data-testid={`add-corner-${c}`} />
          ))}
        </div>
      )}
    </div>
  );
}
