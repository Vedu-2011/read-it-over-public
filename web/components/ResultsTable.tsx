export type ResultsData = {
  caption: string;
  columns: string[];
  rows: string[][];
  notes: string[];
};

/** Filled only from data/results.json after the frozen test run. Until then it shows a plain sentence with no numbers. */
export function ResultsTable({ data }: { data: ResultsData }) {
  const ready = data.columns.length > 0 && data.rows.length > 0;
  if (!ready) {
    return (
      <p className="mt-4 max-w-[60ch] text-[var(--ink-2)]" data-testid="results-empty">
        The results go here after the final test on files the reader has never seen. Until that run is done, I’m not showing any scores.
      </p>
    );
  }
  return (
    <div className="surface mt-6 overflow-x-auto" data-testid="results-table">
      <table className="results w-full text-left">
        {data.caption && <caption className="mb-3 text-left font-medium">{data.caption}</caption>}
        <thead>
          <tr>
            {data.columns.map((c) => (
              <th key={c} scope="col">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, r) => (
            <tr key={r}>
              {row.map((cell, c) =>
                c === 0 ? (
                  <th key={c} scope="row">{cell}</th>
                ) : (
                  <td key={c} className="tnum">{cell}</td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {data.notes.length > 0 && (
        <ul className="mt-4 space-y-1 text-[0.95rem] text-[var(--ink-2)]">
          {data.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
