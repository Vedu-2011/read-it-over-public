import type { CSSProperties } from "react";

export const percent = (n: number, of: number) => `${Math.round((100 * n) / of)}%`;

export type TestSet = { files: number; of: number; found: number; right: number };

/** One score: the big number, a bar as long as the number, and the count behind it. */
function Score({ n, of, kind }: { n: number; of: number; kind: "found" | "right" }) {
  return (
    <td role="cell">
      <b>{percent(n, of)}</b>
      <i className={kind} style={{ "--part": n / of } as CSSProperties} aria-hidden="true" />
      <span>{n} of {of}</span>
    </td>
  );
}

/** The final test, one row for each set of files, all the same size. The numbers come from data/evidence-numbers.json.
    The rows are laid out as a grid, so the table's roles are written out. */
export function ResultsTable({ rows }: { rows: { what: string; set: TestSet; more?: string }[] }) {
  return (
    <table id="results" role="table" className="score tnum" data-testid="final-test">
      <caption className="sr-only">The final test, one row for each set of files</caption>
      <thead role="rowgroup">
        <tr role="row">
          <td role="cell" />
          <th role="columnheader" scope="col">Found</th>
          <th role="columnheader" scope="col">Read right</th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {rows.map(({ what, set, more }) => (
          <tr role="row" key={what}>
            <th role="rowheader" scope="row">{what}<span>{set.of} pieces, {set.files} files</span>{more && <span>{more}</span>}</th>
            <Score kind="found" n={set.found} of={set.of} />
            <Score kind="right" n={set.right} of={set.of} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}
