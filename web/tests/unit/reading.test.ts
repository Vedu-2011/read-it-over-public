import { describe, expect, it, vi } from "vitest";
import { DAMAGED, engineProblem, fileProblem, LOCKED, NO_FACTS, NO_READER, openProblem, pageLines, pageList, readyPages, TRIPPED, type PageRead } from "../../components/player/reading";
import { drawingNote, drawingWords, finishSay, statement } from "../../components/player/Finish";
import { spokenBefore } from "../../components/player/copy";
import { standing } from "../../components/player/report";
import { readFrom } from "../../components/player/voice";
import type { Line } from "../../components/player/script";
import { buildWebCopy } from "../../lib/webcopy";
import { sampleReading } from "./fixtures";

const bytes = (s: string) => new TextEncoder().encode(s);
const read = (over: Partial<PageRead> = {}): PageRead => ({ readings: [], facts: NO_FACTS, failed: false, ...over });
const text = (page: number) => ({ page, items: [] });

describe("fileProblem", () => {
  it("lets a PDF through", () => expect(fileProblem(bytes("%PDF-1.7 rest"))).toBeNull());
  it("names an empty file, a renamed Word file and anything else", () => {
    expect(fileProblem(new Uint8Array())?.message).toMatch(/empty/);
    expect(fileProblem(bytes("PK\u0003\u0004"))?.message).toMatch(/Word or Office/);
    expect(fileProblem(bytes("hello"))?.message).toMatch(/isn't a PDF/);
  });
  it("turns away a file that is too big", () => expect(fileProblem(new Uint8Array(), 26 * 1024 * 1024)?.message).toMatch(/25 MB/));
});

describe("engineProblem", () => {
  it("tells a lost connection and an encrypted file apart", () => {
    expect(engineProblem("TypeError: Failed to fetch")).toBe(NO_READER);
    expect(engineProblem("TypeError: Load failed")).toBe(NO_READER); // Safari
    expect(engineProblem("Could not load numpy.whl")).toBe(NO_READER); // the worker's own words for any lost download
    expect(engineProblem("File has not been decrypted").message).toBe("This PDF is encrypted, so I can't fix it.");
    expect(engineProblem("cryptography>=3.1 is required for AES algorithm").message).toBe("This PDF is encrypted, so I can't fix it.");
    expect(engineProblem("KeyError: '/Kids'")).toBe(TRIPPED);
  });
  it("never blames a password: the page library already opened the file without one", () => {
    // from pypdf's own trace for a file locked with AES-256 that opens for anyone: the names of its steps say "password"
    const raw = [
      "Traceback (most recent call last):",
      "    self._handle_encryption(password)",
      "    key = AlgV5.verify_owner_password(",
      "        self.values.user_password_value,",
      "    raise DependencyError(_DEPENDENCY_ERROR_STR)",
      "pypdf.errors.DependencyError: cryptography>=3.1 is required for AES algorithm",
    ].join("\n");
    expect(engineProblem(raw)).not.toBe(LOCKED);
    expect(engineProblem(raw).message).toBe("This PDF is encrypted, so I can't fix it.");
  });
});

describe("openProblem", () => {
  it("blames the connection in the words of every browser, never the file", () => {
    for (const said of [
      "TypeError: Failed to fetch", // Chrome
      "TypeError: Load failed", // Safari
      "TypeError: NetworkError when attempting to fetch resource.", // Firefox
      "TypeError: error loading dynamically imported module",
      "TypeError: Importing a module script failed.",
      "Error: Failed to fetch the page library: 503",
    ]) expect(openProblem(said), said).toBe(NO_READER);
  });
  it("tells a locked file from a damaged one", () => {
    expect(openProblem("PasswordException: No password given")).toBe(LOCKED);
    expect(openProblem("InvalidPDFException: Invalid PDF structure.")).toBe(DAMAGED);
  });
});

describe("page by page", () => {
  it("counts only pages that are ready from the front", () => {
    expect(readyPages([read(), null, read()], [text(1), text(2), text(3)])).toBe(1);
    expect(readyPages([read(), read()], [text(1)])).toBe(1);
  });
  it("gives a picture page and a failed page a spoken line of their own", () => {
    const info = { n: 4, w: 612, h: 792 } as Parameters<typeof pageLines>[1];
    for (const mode of ["today", "fixed"] as const) {
      expect(pageLines(mode, info, text(4), read({ facts: { ...NO_FACTS, picture: true } }), {})[0]).toMatchObject({ note: true, text: "Page 4 is a picture. I could not read it." });
      expect(pageLines(mode, info, text(4), read({ failed: true }), {})[0].text).toBe("I could not read page 4.");
    }
  });
  it("writes page lists the way people do", () => {
    expect(pageList([4])).toBe("Page 4");
    expect(pageList([4, 7, 9])).toBe("Pages 4, 7 and 9");
  });
  it("puts a note in the web copy for a page it could not read", () => {
    expect(buildWebCopy("t", [text(1)], [], {}, { 1: "Page 1 is a picture." })).toContain("<strong>Page 1 is a picture.</strong>");
  });
});

describe("standing", () => {
  const unsure = sampleReading({ id: "u", status: "cant_tell", why: "low_confidence" });
  it("counts a teacher's answer as read", () => {
    const pages = [read({ readings: [sampleReading(), unsure] })];
    expect(standing(pages, {}, null)).toMatchObject({ found: 2, read: 1, left: 1, inPdf: 1 });
    expect(standing(pages, { u: "one half" }, null)).toMatchObject({ read: 2, left: 0, inPdf: 2 });
  });
  const tagged = { ...NO_FACTS, tagged: true };
  it("waits for the writer before it says anything about a page with its own tags", () => {
    expect(standing([read({ readings: [sampleReading()], facts: tagged })], {}, null)).toMatchObject({ pending: true, allTagged: false, tagged: [1], tagLeft: [] });
    expect(standing([read({ readings: [sampleReading()] })], {}, null).pending).toBe(false);
  });
  it("counts math written into the file's own tags, math those tags already said, and math that was left out", () => {
    const pages = [
      read({ readings: [sampleReading({ id: "a" }), sampleReading({ id: "b" })], facts: tagged }),
      read({ readings: [sampleReading({ id: "c", page: 2 })], facts: tagged }),
    ];
    const skip = (id: string, tag_why: string) => ({ id, why: "page_already_tagged", tag_why });
    expect(standing(pages, {}, { formulas_written: ["a"], formulas_skipped: [skip("b", "already_spoken"), skip("c", "tag_kind_not_known")] }))
      .toMatchObject({ read: 3, inPdf: 1, spoken: 1, kept: [], allTagged: false, pending: false, tagLeft: [{ page: 2, pieces: 1, ids: ["c"] }] });
  });
  it("never counts an answer as in the PDF when the file kept its old words", () => {
    const pages = [read({ readings: [sampleReading({ id: "a" }), unsure], facts: tagged })];
    const had = (id: string) => ({ id, why: "page_already_tagged", tag_why: "already_spoken" });
    const s = standing(pages, { u: "nine tenths" }, { formulas_written: [], formulas_skipped: [had("a"), had("u")] });
    expect(s).toMatchObject({ read: 2, inPdf: 0, spoken: 1, kept: ["u"], allTagged: false, tagLeft: [{ page: 1, pieces: 1, ids: ["u"] }] });
    // not answered: the file has words for it all the same, so the note counts it and never says an answer goes in
    const open = standing(pages, {}, { formulas_written: [], formulas_skipped: [had("a"), { id: "u", why: "cant_tell", tag_why: "already_spoken" }] });
    expect(open).toMatchObject({ found: 2, read: 1, left: 1, spoken: 1, openSpoken: 1, kept: [] });
    expect(spokenBefore(2, true, 1)).toBe("This PDF already had words for the math I found, so I left it as it was. I did not check those words. That counts one I can't tell. If you answer it, your words go in the web copy only.");
    // a box the teacher drew stands in for it: nothing is left to answer, so the note doesn't ask for it
    const box: [number, number, number, number] = [0, 0, 9, 9];
    const drawn = { id: "m", page: 1, box, bbox: box, words: "nine tenths", holds: { glyphs: [7], rules: [] } } as unknown as NonNullable<Parameters<typeof standing>[3]>[number];
    const marked = { ...unsure, glyphs: [{ i: 7 }] } as unknown as typeof unsure;
    const under = [read({ readings: [sampleReading({ id: "a" }), marked], facts: tagged })];
    expect(standing(under, {}, { formulas_written: [], formulas_skipped: [had("a"), { id: "u", why: "cant_tell", tag_why: "already_spoken" }] }, [drawn])).toMatchObject({ left: 0, replaced: 1, openSpoken: 0 });
    const all = standing([read({ readings: [unsure], facts: tagged })], { u: "nine tenths" }, { formulas_written: [], formulas_skipped: [had("u")] });
    expect(all).toMatchObject({ inPdf: 0, spoken: 0, kept: ["u"], allTagged: false }); // "the math is not in this PDF" would hide the old words
    const on = { reading: false, fixReady: true, fixError: null, count: 1, check: 0, noPdf: true };
    expect(finishSay(all, on)).toBe("The one piece of math I found is in words in the web copy.");
    expect(finishSay(s, { ...on, noPdf: false })).toBe("Every piece of math I found is in words in the web copy.");
  });
  it("never says math is in the PDF when none of it fit into the file's own tags", () => {
    const s = standing([read({ readings: [sampleReading()], facts: tagged })], {}, { formulas_written: [] });
    expect(s).toMatchObject({ read: 1, inPdf: 0, tagged: [1], allTagged: true });
    // nothing in the PDF for another reason: never blamed on tags
    const broken = standing([read({ readings: [sampleReading()], facts: { ...NO_FACTS, broken: true } })], {}, null);
    expect(broken).toMatchObject({ read: 1, inPdf: 0, tagged: [], allTagged: false });
  });
  it("lists pages that failed or are pictures", () => {
    expect(standing([read({ failed: true }), read({ facts: { ...NO_FACTS, picture: true } })], {}, null)).toMatchObject({ failed: [1], picture: [2] });
  });
});

describe("finish words", () => {
  it("counts drawings and tables", () => {
    expect(drawingWords(["diagram"])).toBe("a drawing");
    expect(drawingWords(["diagram", "diagram", "table"])).toBe("2 drawings and a table");
    expect(drawingNote([{ page: 3, kinds: ["diagram"] }])).toBe("Page 3 has a drawing I did not read. Check it by hand.");
    expect(drawingNote([{ page: 3, kinds: ["diagram"] }, { page: 5, kinds: ["diagram", "table"] }])).toBe(
      "Pages 3 and 5 have 2 drawings and a table I did not read. Check them by hand.",
    );
  });
  it("says what is left", () => {
    expect(statement(5, 1, 3)).toBe("I can't tell one piece of math yet.");
    expect(statement(0, 0, 3)).toBe("I found no math to read in this file.");
  });
});

describe("the voice on a file that is still being read", () => {
  it("waits for the next page, says so once, then goes on and ends", () => {
    vi.useFakeTimers();
    const line = (t: string): Line => ({ page: 1, text: t, pieces: [{ text: t, page: 1, rect: [0, 0, 1, 1], start: 0 }] });
    const lines = [line("one")];
    let done = false;
    const said: number[] = [];
    const onWait = vi.fn();
    const onEnd = vi.fn();
    readFrom({ at: (i) => lines[i], done: () => done }, { line: 0, piece: 0 }, { onWord: (c) => said.push(c.line), onWait, onEnd });
    vi.advanceTimersByTime(5000);
    expect(onWait).toHaveBeenCalledTimes(1);
    expect(onEnd).not.toHaveBeenCalled();
    lines.push(line("two"));
    vi.advanceTimersByTime(2000);
    expect(said).toContain(1);
    done = true;
    vi.advanceTimersByTime(2000);
    expect(onEnd).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });
});
