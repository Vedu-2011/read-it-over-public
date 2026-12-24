"use client";
// On the finish: the math a person added by hand, apart from what I found. Each piece can be heard, changed and removed.
import { whyNot, type Added } from "./add";

export interface AddedListProps {
  added: Added[];
  /** pieces the PDF could not take, with why; null = the PDF is still being written */
  skipped: { id: string; why: string }[] | null;
  many: boolean;
  onAdd: (() => void) | null;
  onHear: (text: string) => void;
  onEdit: (a: Added) => void;
  onRemove: (id: string) => void;
  onUndo: (() => void) | null;
  undoWords: string;
}

export function AddedList(p: AddedListProps) {
  const n = p.added.length;
  if (!n && !p.onAdd && !p.onUndo) return null;
  return (
    <section className="pl-added" aria-labelledby="pl-added-title" data-testid="added">
      <h3 id="pl-added-title" className="pl-added-title" tabIndex={-1}>
        {n ? `${n} added by you` : "Did I miss some math?"}
      </h3>
      {n > 0 && (
        <ul>
          {p.added.map((a) => {
            const no = p.skipped?.find((s) => s.id === a.id);
            return (
              <li key={a.id} data-web={no ? true : undefined} data-testid="added-item">
                <p className="pl-added-words">
                  <strong>{a.words}</strong>
                </p>
                <p className="pl-added-where">
                  {p.many && `Page ${a.page}. `}
                  {!p.skipped ? "Writing it into the PDF…" : no ? `In the web copy only. ${whyNot(no.why)}` : "In the PDF."}
                </p>
                <div className="pl-need-actions">
                  <button type="button" className="pl-btn-quiet" onClick={() => p.onHear(a.words)} aria-label={`Hear it: ${a.words}`}>
                    Hear it
                  </button>
                  <button type="button" className="pl-btn-quiet" onClick={() => p.onEdit(a)} aria-label={`Change: ${a.words}`} id={`pl-change-${a.id}`} data-testid="added-change">
                    Change
                  </button>
                  <button type="button" className="pl-btn-quiet" onClick={() => p.onRemove(a.id)} aria-label={`Remove: ${a.words}`} data-testid="added-remove">
                    Remove
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <div className="pl-need-actions">
        {p.onAdd && (
          <button type="button" id="pl-add-finish" className="pl-btn-quiet" onClick={p.onAdd} data-testid="add-open-finish">
            Add math it missed
          </button>
        )}
        {p.onUndo && (
          <button type="button" className="pl-btn-quiet" onClick={p.onUndo} data-testid="added-undo">
            {p.undoWords}
          </button>
        )}
      </div>
    </section>
  );
}
