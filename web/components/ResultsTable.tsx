export const percent = (n: number, of: number) => `${Math.round((100 * n) / of)}%`;

export type TestSet = { files: number; of: number; found: number; right: number };

/** The final test, one row for each set of files. The numbers come from data/evidence-numbers.json. */
export function ResultsTable({ rows }: { rows: { what: string; set: TestSet }[] }) {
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
        {rows.map(({ what, set }) => (
          <tr role="row" key={what}>
            <th role="rowheader" scope="row">{what}<span>{set.of} pieces, {set.files} files</span></th>
            <td role="cell">{percent(set.found, set.of)}<span>{set.found} of {set.of}</span></td>
            <td role="cell">{percent(set.right, set.of)}<span>{set.right} of {set.of}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
