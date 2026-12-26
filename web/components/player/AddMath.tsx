"use client";
// "Add math it missed": the teacher points at a spot, sees it up close, says what it is, and the words go into the same PDF.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { PhraseKind } from "@/lib/engine-client";
import { cropReadings, type Crop } from "@/lib/pdf";
import type { Look } from "@/lib/types";
import type { PageText } from "@/lib/webcopy";
import { asReading, fromPdf, moved, spotAt, textLines, toPdf, whyNot, type Added, type Spot } from "./add";
import type { PageInfo, PdfDoc } from "./pages";
import type { Rect } from "./script";
import { plain } from "./plain";

/** After the box stops moving for this long I look under it. */
const SETTLE_MS = 220;
const AROUND_PT = 14;
/** Letters in one piece. A long proof fits; a pasted page does not. */
const MAX_WORDS = 1000;

const SHORTCUTS: { kind: PhraseKind; name: string; fields: string[] }[] = [
  { kind: "fraction", name: "Fraction", fields: ["Top", "Bottom"] },
  { kind: "power", name: "Power", fields: ["Number", "Power"] },
  { kind: "root", name: "Root", fields: ["Under the root"] },
  { kind: "mixed", name: "Mixed number", fields: ["Whole", "Top", "Bottom"] },
];

export interface AddMathProps {
  pdf: PdfDoc;
  infos: PageInfo[];
  texts: PageText[];
  page: number;
  spot: Spot | null;
  /** the piece being changed, if this is not a new one */
  editing: Added | null;
  /** what happened to the last piece added here */
  last: { words: string; status: "writing" | "in" | "web"; why?: string } | null;
  /** the next spot I can't read: on this page first, then on the others */
  next: { page: number; spot: Spot } | null;
  /** some of them were already opened and left */
  begun: boolean;
  phrase: (kind: PhraseKind, parts: string[]) => Promise<string>;
  lookUnder: (page: number, box: Rect) => Promise<Look>;
  /** changes when anything else on the page got or lost words: the spot is then looked at again */
  around: string;
  onSpot: (page: number, spot: Spot | null) => void;
  onHear: (text: string) => void;
  onSave: (piece: Omit<Added, "id">) => void;
  onUndo: (() => void) | null;
  /** another button would have closed this over half-typed words */
  saveFirst: boolean;
  onClose: () => void;
  onLive: (text: string) => void;
}

type Seen = { key: string; look: Look | null; crop: Crop | null };

/** A list to choose from. A mouse or finger chooses at once. With the keyboard the arrow keys only go through the list
    (on Windows each step counts as a choice), and Enter or the button takes it. */
function Choose({ first, options, use, onChoose, id }: { first: string; options: string[]; use: string; onChoose: (i: number) => void; id: string }) {
  const [at, setAt] = useState("");
  const keyed = useRef(false);
  const take = (value: string) => value && onChoose(Number(value));
  return (
    <>
      <select
        value={at}
        onPointerDown={() => (keyed.current = false)}
        onKeyDown={(e) => {
          keyed.current = true;
          if (e.key !== "Enter" || !at) return;
          e.preventDefault();
          take(at);
        }}
        onChange={(e) => (keyed.current ? setAt(e.target.value) : take(e.target.value))}
        data-testid={id}
      >
        <option value="">{first}</option>
        {options.map((o, i) => (
          <option key={i} value={i}>
            {o}
          </option>
        ))}
      </select>
      {at && (
        <button type="button" className="pl-btn-quiet" onClick={() => take(at)} data-testid={`${id}-use`}>
          {use}
        </button>
      )}
    </>
  );
}

export function AddMath(p: AddMathProps) {
  const { editing, spot, page } = p;
  const info = p.infos[page - 1];
  const title = useRef<HTMLHeadingElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const [words, setWords] = useState(editing?.words ?? "");
  const [own, setOwn] = useState(!!editing); // the words were typed by a person: my guess never replaces them
  const [seen, setSeen] = useState<Seen | null>(null);
  const [short, setShort] = useState<(typeof SHORTCUTS)[number] | null>(null);
  const lines = useMemo(() => textLines(info, p.texts[page - 1].items), [info, p.texts, page]);

  useEffect(() => title.current?.focus({ preventScroll: true }), []);
  useLayoutEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [words, spot]);

  // ---- look under the box once it rests ----
  const box = spot ? toPdf(info, spot) : null;
  const key = box ? `${page}|${box.join(",")}|${p.around}` : "";
  const now = useRef(key);
  const latest = useRef({ ...p, own });
  useLayoutEffect(() => {
    now.current = key;
    latest.current = { ...p, own };
  });
  useEffect(() => {
    if (!box) return;
    const t = setTimeout(async () => {
      const q = latest.current;
      const [look, crop] = await Promise.all([
        q.lookUnder(page, box).catch((err) => {
          console.error("Could not look under the box", err);
          return null;
        }),
        cropReadings(q.pdf, [asReading({ id: "spot", page, box, bbox: box, words: "", text: "" })], AROUND_PT)
          .then((c) => c.spot ?? null)
          .catch(() => null),
      ]);
      if (now.current !== key) return;
      setSeen({ key, look, crop });
      if (!latest.current.own) setWords(look?.guess ?? "");
      q.onLive(sayLook(look));
    }, SETTLE_MS);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const ready = !!seen && seen.key === key;
  const look = ready ? seen.look : null;
  const guess = look?.guess ?? "";
  const isGuess = !own && !!guess && words === guess;
  const said = plain(words);
  const covered = !!look && look.why === "already_read";
  const moves = moved(editing, look);
  const webOnly = ready && (!look || !!look.why);
  const canSave = ready && !covered && !!said;

  const insert = (text: string) => {
    const el = area.current;
    const fresh = isGuess || !said || !el;
    const [from, to] = fresh ? [0, words.length] : [el.selectionStart, el.selectionEnd];
    const next = plain(`${words.slice(0, from)} ${text} ${words.slice(to)}`);
    setWords(next);
    setOwn(true);
    setShort(null);
    p.onLive(`The words are now: ${next}.`);
    el?.focus({ preventScroll: true });
  };

  // a shortcut's answer takes a moment: it goes into the words as they are then, not as they were at the press
  const insertNow = useRef(insert);
  useLayoutEffect(() => {
    insertNow.current = insert;
  });

  /** the list that was used goes away, so the keyboard goes on from the top of the panel */
  const choose = (s: Spot) => {
    p.onSpot(page, s);
    title.current?.focus({ preventScroll: true });
  };

  const save = () => {
    if (!box || covered) return;
    if (!ready) return p.onLive("Still looking at that spot. Try again in a moment.");
    if (!said) {
      p.onLive("Type the words first.");
      return area.current?.focus({ preventScroll: true });
    }
    p.onSave({ page, box, words: said, bbox: look && look.kind !== "nothing" && look.bbox ? look.bbox : box, text: look?.text ?? "", holds: look?.holds });
    setWords("");
    setOwn(false);
    setShort(null);
    title.current?.focus({ preventScroll: true });
  };

  return (
    <section className="pl-add" aria-labelledby="pl-add-title" data-testid="add-panel" data-spot={spot ? true : undefined}
      onKeyDown={(e) => {
        if (e.key === "Escape" && !e.nativeEvent.isComposing) p.onClose();
      }}
    >
      <div className="pl-add-head">
        <h2 id="pl-add-title" ref={title} tabIndex={-1} className="pl-add-title">
          {editing ? "Change what it says" : "Add math it missed"}
        </h2>
        <button type="button" className="pl-btn-quiet" onClick={p.onClose} data-testid="add-close">
          {editing || spot ? "Cancel" : "Done"}
        </button>
      </div>

      {!spot && (
        <>
          {p.last && (
            <div className="pl-add-last" data-testid="add-last" data-web={p.last.status === "web" || undefined}>
              <p>
                {p.last.status === "web" ? "In the web copy only" : p.last.status === "in" ? "It is in the PDF" : "Writing it into the PDF"}: <strong>{p.last.words}</strong>
              </p>
              {p.last.status === "web" && p.last.why && <p>{whyNot(p.last.why)}</p>}
              {p.onUndo && (
                <button type="button" className="pl-btn-quiet" onClick={p.onUndo} data-testid="add-undo">
                  Undo
                </button>
              )}
            </div>
          )}
          {p.next && (
            <button
              type="button"
              className="pl-btn"
              onClick={() => {
                p.onSpot(p.next!.page, p.next!.spot);
                title.current?.focus({ preventScroll: true });
              }}
              data-testid="add-next"
            >
              {p.last || p.begun ? "Next" : "First"} spot I can’t read{p.next.page !== page && `, on page ${p.next.page}`}
            </button>
          )}
          <p className="pl-add-how">Drag a box around {p.last ? "the next one" : "the math"} on the page, or tap it.</p>
        </>
      )}
      {!spot && (
        <div className="pl-add-keys">
          {lines.length > 0 && (
            <label>
              Or pick a line{p.infos.length > 1 ? ` on page ${page}` : ""}
              <Choose key={page} first="Choose a line" options={lines.map((l) => l.label)} use="Use this line" onChoose={(i) => choose(lines[i].spot)} id="add-line" />
            </label>
          )}
          <button
            type="button"
            className="pl-btn-quiet"
            onClick={() => {
              p.onSpot(page, spotAt(info, info.w / 2, info.h / 4));
              requestAnimationFrame(() => {
                const el = document.querySelector<HTMLElement>('[data-testid="add-box"]');
                el?.focus({ preventScroll: true });
                el?.scrollIntoView({ block: "center" });
              });
            }}
            data-testid="add-keys"
          >
            Use the keyboard
          </button>
        </div>
      )}

      {spot && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save();
          }}
        >
          <div className="pl-add-crop" aria-busy={!ready} data-testid="add-crop">
            {seen?.crop ? (
              <span className="pl-need-marks" style={{ width: seen.crop.width }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={seen.crop.src} width={seen.crop.width} height={seen.crop.height} alt={`The spot you chose on page ${page}`} />
                {seen.crop.frame && <span className="pl-add-frame" style={{ left: `${seen.crop.frame.left}%`, top: `${seen.crop.frame.top}%`, width: `${seen.crop.frame.width}%`, height: `${seen.crop.frame.height}%` }} aria-hidden="true" />}
              </span>
            ) : (
              <span>Looking…</span>
            )}
          </div>

          {look && look.taken.length > 0 && (
            <p className="pl-add-note" data-testid="add-taken">
              {covered ? "This already has words" : "Part of this already has words, and stays as it is"}: {look.taken.map((t) => `“${t.words}”`).join(", ")}.{covered && " Move the box to math that isn’t marked yet."}
            </p>
          )}
          {ready && !covered && webOnly && (
            <p className="pl-add-note" data-testid="add-why">
              {look ? whyNot(look.why) : "I couldn't look at this spot."} Your words can still go in the web copy, a page any browser can open.
            </p>
          )}
          {look?.whole && (
            <button type="button" className="pl-btn-quiet" onClick={() => choose(fromPdf(info, look.whole!))} data-testid="add-whole">
              Take the whole {look.why === "part_of_a_picture" ? "picture" : "drawing"}
            </button>
          )}
          {!covered && !!look?.left.length && (
            <p className="pl-add-note" data-testid="add-left">
              {leftOut(look)}
            </p>
          )}
          {moves && (
            <p className="pl-add-note" data-testid="add-moves">
              The words move to this spot. The first spot won’t have any.
            </p>
          )}

          {!covered && !!look?.parts.length && (
            <div className="pl-add-note" data-testid="add-parts">
              <p>There are plain words in this box. What you type replaces all of it.</p>
              <label>
                Pick only the math
                <Choose key={key} first="All of it" options={look.parts.map((w) => w.text)} use="Use this part" onChoose={(i) => choose(fromPdf(info, look.parts[i].bbox))} id="add-part" />
              </label>
            </div>
          )}

          {!covered && (
            <>
              <label className="pl-add-label" htmlFor="pl-add-words" data-testid="add-label">
                {isGuess ? "My guess. Is this right?" : "What does it say?"}
              </label>
              <textarea
                ref={area}
                id="pl-add-words"
                rows={1}
                maxLength={MAX_WORDS}
                spellCheck={false} // some spell checkers send what is typed to a company
                value={words}
                onChange={(e) => {
                  setWords(e.target.value);
                  setOwn(!!e.target.value.trim());
                }}
                onKeyDown={(e) => {
                  if (e.key !== "Enter" || e.nativeEvent.isComposing) return;
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }}
                placeholder="Type the words here"
                autoComplete="off"
                enterKeyHint="done"
                data-typed={own && said && said !== plain(editing?.words ?? "") ? true : undefined}
                data-testid="add-words"
              />
              {p.saveFirst && (
                <p className="pl-add-note" data-testid="add-first">
                  Add these words or press Cancel first. Then you can check my guesses.
                </p>
              )}
              <div className="pl-add-shorts" role="group" aria-label="Shortcuts for the words">
                {SHORTCUTS.map((s) => (
                  <button key={s.kind} type="button" className="pl-btn-quiet" aria-expanded={short?.kind === s.kind} onClick={() => setShort(short?.kind === s.kind ? null : s)} data-testid={`short-${s.kind}`}>
                    {s.name}
                  </button>
                ))}
              </div>
              {short && <Shortcut key={short.kind} short={short} phrase={p.phrase} onWords={(w) => insertNow.current(w)} />}
              <div className="pl-add-actions">
                <button type="submit" className="pl-btn" aria-disabled={!canSave || undefined} data-testid="add-save">
                  {webOnly ? "Add to the web copy" : moves ? "Move the words here" : editing ? "Save" : "Add to the PDF"}
                </button>
                <button type="button" className="pl-btn-quiet" onClick={() => said && p.onHear(said)} disabled={!said} data-testid="add-hear">
                  Hear it
                </button>
              </div>
            </>
          )}
        </form>
      )}
    </section>
  );
}

const leftOut = (look: Look) => `I left out ${look.left.map((w) => `“${w}”`).join(" and ")}, because the box only touches ${look.left.length > 1 ? "them" : "it"}.`;

const sayLook = (look: Look | null) => (look?.left.length ? `${leftOut(look)} ` : "") + sayMarks(look);

function sayMarks(look: Look | null): string {
  if (!look) return "I couldn't look at this spot.";
  if (look.why === "already_read") return `This already has words: ${look.taken.map((t) => t.words).join(", ")}.`;
  if (look.whole) return `${whyNot(look.why)} You can take the whole ${look.why === "part_of_a_picture" ? "picture" : "drawing"}.`;
  if (look.why) return whyNot(look.why);
  if (look.guess) return `My guess: ${look.guess}. Is this right?`;
  if (look.parts.length) return "There are plain words in this box. What you type replaces all of it. You can pick only the math.";
  return look.text ? `In the box: ${look.text}. Type what it says.` : "There is a drawing in the box. Type what it says.";
}

function Shortcut({ short, phrase, onWords }: { short: (typeof SHORTCUTS)[number]; phrase: AddMathProps["phrase"]; onWords: (w: string) => void }) {
  const [parts, setParts] = useState(() => short.fields.map(() => ""));
  const [no, setNo] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  const open = useRef(false); // closed before the answer came: that answer is for a piece that is already saved
  useEffect(() => {
    open.current = true;
    first.current?.focus({ preventScroll: true });
    return () => {
      open.current = false;
    };
  }, []);
  const go = async () => {
    const words = await phrase(short.kind, parts).catch(() => "");
    if (!open.current) return;
    if (words) onWords(words);
    else setNo(true);
  };
  return (
    <div className="pl-add-short" role="group" aria-label={short.name}>
      {short.fields.map((f, i) => (
        <label key={f}>
          {f}
          <input
            ref={i ? undefined : first}
            value={parts[i]}
            onChange={(e) => {
              setNo(false);
              setParts(parts.map((v, k) => (k === i ? e.target.value : v)));
            }}
            onKeyDown={(e) => {
              if (e.key !== "Enter") return;
              e.preventDefault();
              void go();
            }}
            autoComplete="off"
            spellCheck={false}
            autoCapitalize="off"
            data-typed={parts[i].trim() ? true : undefined}
            data-testid={`short-field-${i}`}
          />
        </label>
      ))}
      <button type="button" className="pl-btn-quiet" onClick={() => void go()} data-testid="short-go">
        Put it in
      </button>
      {no && (
        <p role="alert" data-testid="short-no">
          Fill each box with numbers, letters or signs like +. Or type the words yourself.
        </p>
      )}
    </div>
  );
}
