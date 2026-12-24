// The site's own numbers all live in web/data/evidence-numbers.json. This builds that file from the evidence in the repo.
//   node web/scripts/evidence-numbers.mjs           write it, and say which numbers moved
//   node web/scripts/evidence-numbers.mjs --check   change nothing, exit 1 if the file is older than the evidence
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const out = path.join(repo, "web/data/evidence-numbers.json");
const read = (p) => readFileSync(path.join(repo, p), "utf8");
const json = (p) => JSON.parse(read(p));

function counted(md, who) {
  const m = new RegExp(`${who}[^.]*? had (\\d+) flagged expressions among (\\d+) detected candidates in (\\d+) checked PDFs`).exec(md);
  if (!m) throw new Error(`data/HOW-COMMON.md no longer has the ${who} count sentence`);
  return m.slice(1).map(Number);
}

export function build() {
  const md = read("data/HOW-COMMON.md");
  const [nyFlagged, nyFound, nyFiles] = counted(md, "New York");
  const [maFlagged, maFound, maFiles] = counted(md, "Massachusetts");
  const dev = json("docs/evidence/dev-table.json");
  const rules = dev.official.engine_rules.strata.overall;
  const model = dev.official.engine_model.strata.overall;
  const ai = json("docs/evidence/plain-ai.json");
  const { picture, text } = ai.cross_check;
  const sheets = json("docs/evidence/worksheets.json");
  const seen = sheets.modes[sheets.default_mode].total;
  const first = json("docs/evidence/dev4-first-look.json");
  const fresh = first.modes[first.default_mode].total;
  const tagged = json("docs/evidence/tagged-practice.json").total;
  const files = (docs) => (Array.isArray(docs) ? docs.length : typeof docs === "number" ? docs : Object.keys(docs).length);
  return {
    _source: "Built by web/scripts/evidence-numbers.mjs from data/HOW-COMMON.md and docs/evidence (dev-table, plain-ai, worksheets, dev4-first-look, tagged-practice). Do not edit by hand. tests/unit/evidence-numbers.test.ts fails when it drifts.",
    common: { nyFlagged, nyFound, nyFiles, maFlagged, maFound, maFiles },
    rulesOrModel: { total: dev.eligible, rulesRight: rules.exact, rulesAnswered: rules.answered, modelRight: model.exact, modelAnswered: model.answered },
    plainClaude: {
      total: ai.labels, picture: ai.found.picture.found, text: ai.found.text.found, mine: ai.found["Read It Over"].found,
      agreeTotal: picture.same + (picture.different ?? 0), agreePicture: picture.same, agreeText: text.same,
      pictureItems: ai.picture_items, onlyPicture: ai.only_picture.length, dollars: ai.dollars,
    },
    practice: { files: files(sheets.docs), of: seen.labels, found: seen.found, right: seen.right_wording, cantTell: seen.cant_tell },
    firstLook: { files: files(first.docs), pages: files(first.pages), of: fresh.labels, found: fresh.found, right: fresh.right_wording, cantTell: fresh.cant_tell, written: first.written.written },
    tagged: { of: tagged.on_tagged_pages, written: tagged.on_tagged_pages_written_after, writtenBefore: tagged.on_tagged_pages_written_before },
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const next = build();
  const was = JSON.parse(readFileSync(out, "utf8"));
  const moved = [];
  for (const [group, values] of Object.entries(next)) {
    if (group === "_source") continue;
    for (const [k, v] of Object.entries(values)) if (was[group]?.[k] !== v) moved.push(`${group}.${k}: ${was[group]?.[k] ?? "new"} -> ${v}`);
  }
  if (process.argv.includes("--check")) {
    console.log(moved.length ? `web/data/evidence-numbers.json is old:\n  ${moved.join("\n  ")}` : "the site's numbers match the evidence");
    process.exit(moved.length ? 1 : 0);
  }
  writeFileSync(out, `${JSON.stringify(next, null, 2)}\n`);
  console.log(moved.length ? `numbers that moved:\n  ${moved.join("\n  ")}` : "no number moved");
}
