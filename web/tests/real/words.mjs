// Holds the page's own words for parts of an expression (components/player/explore.ts) against the engine's words, on real readings.
// Usage: node tests/real/words.mjs readings.json   where the file is {"teacher": [Reading...], "over": [Reading...]}
import fs from "node:fs";
import { sayNode } from "../../components/player/explore.ts";

let same = 0;
const different = [];
for (const file of process.argv.slice(2)) {
  const read = JSON.parse(fs.readFileSync(file, "utf8"));
  for (const style of ["teacher", "over"]) {
    for (const r of read[style]) {
      if (r.status !== "ok" || !r.tree) continue;
      const mine = sayNode(r.tree, style);
      if (mine === r.speech) same++;
      else different.push(`${style}\n  engine: ${r.speech}\n  page:   ${mine}`);
    }
  }
}
console.log(`${same} the same, ${different.length} different`);
console.log(different.slice(0, 40).join("\n"));
if (!same) console.log("nothing was compared: give it a readings file");
process.exit(different.length || !same ? 1 : 0);
