import { describe, expect, test } from "vitest";
import { fixedScript, todayScript } from "@/components/player/script";
import { buildWebCopy } from "@/lib/webcopy";
import { sampleReading } from "./fixtures";

const page = {
  page: 1,
  items: [
    { str: "Which fraction is equivalent to", x: 20, y: 505, w: 70, h: 10 },
    { str: "4", x: 102, y: 511, w: 5, h: 8 },
    { str: "4", x: 102, y: 501, w: 5, h: 8 },
    { str: "?", x: 115, y: 505, w: 4, h: 10 },
  ],
};

describe("buildWebCopy", () => {
  test("replaces the fraction's marks with MathML on the same line", () => {
    const html = buildWebCopy("Sample", [page], [sampleReading()], {});
    expect(html).toContain("Which fraction is equivalent to");
    expect(html).toMatch(/equivalent to <math[^>]*><mfrac><mn>4<\/mn><mn>4<\/mn><\/mfrac><\/math> \?/);
    expect(html).toContain('<html lang="en">');
  });

  test("the saved page can run nothing and ask for nothing, and words from a PDF stay words", () => {
    const evil = '<img src=x onerror=alert(1)><script>alert(2)</script>';
    const html = buildWebCopy(evil, [{ page: 1, items: [{ str: evil, x: 20, y: 505, w: 70, h: 10 }] }], [sampleReading({ mathml: evil, speech: evil })], {});
    expect(html).toContain(`<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">`);
    expect(html).not.toMatch(/<(img|script)/);
  });

  test("keeps the page's own marks for an unconfirmed Can't tell, and says so", () => {
    const html = buildWebCopy("Sample", [page], [sampleReading({ status: "cant_tell", why: "low_confidence" })], {});
    expect(html).not.toContain("<mfrac>");
    expect(html).toContain("Which fraction is equivalent to <mark>[Math I can't tell. A person needs to check it. The file says: 4 4]</mark> ?");
  });

  test("a piece whose place nobody knows takes no words from its line: it stands after them", () => {
    const lost = sampleReading({ status: "cant_tell", why: "letters_not_sure", glyphs: [{ ch: "e", bbox: [40, 505, 46, 515] }] as never, bbox: [38, 500, 60, 515] });
    const flat = { page: 1, items: [{ str: "Which fraction is equivalent to one half?", x: 20, y: 505, w: 170, h: 10 }] };
    const line = "Which fraction is equivalent to one half?";
    expect(buildWebCopy("Sample", [flat], [lost], {})).toContain(`<p>${line} <mark>[Math I can't tell. A person needs to check it.]</mark></p>`);
    expect(buildWebCopy("Sample", [flat], [lost], { "p1-e1": "four fourths" })).toContain(`<p>${line} <span role="math" aria-label="four fourths">`);
    expect(todayScript([flat], [lost]).map((l) => l.text)).toEqual([line]);
    expect(fixedScript([flat], [lost], { "p1-e1": "four fourths" }).map((l) => l.text)).toEqual([`${line} four fourths`]);
  });

  test("uses the teacher's words for a confirmed Can't tell", () => {
    const html = buildWebCopy("Sample", [page], [sampleReading({ status: "cant_tell", why: "low_confidence", mathml: "" })], { "p1-e1": "four out of four" });
    expect(html).toContain('aria-label="four out of four"');
  });

  test("escapes text from the PDF", () => {
    const evil = { page: 1, items: [{ str: "<img src=x onerror=alert(1)>", x: 0, y: 0, w: 10, h: 10 }] };
    expect(buildWebCopy("<b>t</b>", [evil], [], {})).not.toContain("<img");
  });
});
