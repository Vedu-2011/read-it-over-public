import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import numbers from "@/data/evidence-numbers.json";

/* The pages may only show numbers that the evidence files still say. When an evidence file is made again and a number moves,
   this fails: update data/evidence-numbers.json and read the sentences around it again. */
const repo = path.resolve(import.meta.dirname, "../../..");
const read = (p: string) => readFileSync(path.join(repo, p), "utf8");

describe("numbers on the pages match the evidence files", () => {
  it("how common: the New York and Massachusetts counts", () => {
    const md = read("data/HOW-COMMON.md");
    const c = numbers.common;
    expect(md).toContain(`had ${c.nyFlagged} flagged expressions among ${c.nyFound} detected candidates in ${c.nyFiles} checked PDFs`);
    expect(md).toContain(`had ${c.maFlagged} flagged expressions among ${c.maFound} detected candidates in ${c.maFiles} checked PDFs`);
  });

  it("rules or a model", () => {
    const t = JSON.parse(read("docs/evidence/dev-table.json"));
    const rules = t.official.engine_rules.strata.overall;
    const model = t.official.engine_model.strata.overall;
    expect(numbers.rulesOrModel).toEqual({
      total: t.eligible, rulesRight: rules.exact, rulesAnswered: rules.answered, modelRight: model.exact, modelAnswered: model.answered,
    });
  });

  it("compared with plain Claude", () => {
    const p = JSON.parse(read("docs/evidence/plain-ai.json"));
    const { picture, text } = p.cross_check;
    expect(picture.same + (picture.different ?? 0)).toBe(text.same + (text.different ?? 0));
    expect(numbers.plainClaude).toEqual({
      total: p.labels, picture: p.found.picture.found, text: p.found.text.found, mine: p.found["Read It Over"].found,
      agreeTotal: picture.same + (picture.different ?? 0), agreePicture: picture.same, agreeText: text.same,
      pictureItems: p.picture_items, onlyPicture: p.only_picture.length, dollars: p.dollars,
    });
  });
});
