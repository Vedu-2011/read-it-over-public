import data from "@/data/how-story.json";
import { More } from "./More";

/* New York's missing letters. Counts and the before/after line come from web/data/how-story.json
   (web/scripts/how-story.py: every page read with and without the engine's swapped-halves fix, then PDFium asked at each
   changed letter's own box, on the real files). */

interface FileCount { doc: string; letters: number; pages: number }
interface Part { t: string; sup: boolean }
interface Letters {
  total: number;
  pages: number;
  pi: number;
  pdfiumEmpty: number;
  files: FileCount[];
  line: { source: string; image: { src: string; w: number; h: number }; before: string; beforeTool: string; after: string; afterParts: Part[] };
}

const L = data.letters as unknown as Letters;
const grade = (doc: string) => doc.replace(/^ny2023g/, "");

export function MissingLetters() {
  const withLetters = L.files.filter((f) => f.letters > 0);
  const without = L.files.filter((f) => f.letters === 0).map((f) => grade(f.doc));
  return (
    <>
      <p className="how-huge" aria-hidden="true">{L.total}</p>
      <p className="how-big">math letters on {L.pages} pages come out of the file as nothing at all.</p>

      <dl className="letters-pair">
        <div className="letters-row is-before">
          <dt>Copied out by PDFium, Chrome&rsquo;s PDF engine</dt>
          <dd>{L.line.before}</dd>
        </div>
        <div className="letters-row is-after">
          <dt>Read by Read It Over</dt>
          <dd>
            {L.line.afterParts.map((p, k) => (p.sup ? <sup key={k}>{p.t}</sup> : <span key={k}>{p.t}</span>))}
          </dd>
        </div>
      </dl>
      <figure className="letters">
        <div className="letters-scroll" tabIndex={0} role="region" aria-label="The printed line, scrolls sideways on small screens">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={L.line.image.src} width={L.line.image.w} height={L.line.image.h} loading="lazy" decoding="async" alt={`The printed line: ${L.line.after}, with the 3 written as a power of c.`} />
        </div>
        <figcaption>{L.line.source}</figcaption>
      </figure>

      <More about="the missing letters">
        <p>
          In New York&rsquo;s released 2023 tests, {L.total} math letters on {L.pages} pages ({L.total - L.pi} algebra letters like x and y,
          plus {L.pi} &pi; signs) are stored with the two halves of each character the wrong way round. PDFium, the PDF engine inside
          Chrome, gives nothing for {L.pdfiumEmpty === L.total ? "every one of them" : `${L.pdfiumEmpty} of them`}, so when you copy the text,
          or a tool reads it through PDFium, those letters are simply not there. The halves say which one goes first, so Read It Over puts
          each letter back.
        </p>
        <table className="letters-table tnum">
          <caption className="sr-only">Missing letters in each New York 2023 test</caption>
          <thead>
            <tr>
              <th scope="col">Grade</th>
              <th scope="col">Letters</th>
              <th scope="col">Pages</th>
            </tr>
          </thead>
          <tbody>
            {withLetters.map((f) => (
              <tr key={f.doc}>
                <th scope="row">{grade(f.doc)}</th>
                <td>{f.letters}</td>
                <td>{f.pages}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          Grades {without.join(" and ")} have none. &ldquo;Before&rdquo; is {L.line.beforeTool}. I counted the letters that read differently when Read
          It Over&rsquo;s fix for the swapped halves is turned off.
        </p>
      </More>
    </>
  );
}
