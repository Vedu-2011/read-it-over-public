import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { HAVE_WORDS, MEASURED } from "@/lib/count";
import { siteMeta } from "@/lib/share";

const root = path.resolve(import.meta.dirname, "../../..");

describe("what a tab, a search result and a shared link say", () => {
  it("opens with the count, and the count is the survey's", () => {
    const meta = siteMeta("");
    expect(meta.title).toMatchObject({ default: expect.stringMatching(/^24 of 74 /) });
    expect(meta.description).toMatch(/^24 of 74 /);
    expect(readFileSync(path.join(root, "docs/survey/RESULTS.md"), "utf8")).toContain(
      `${HAVE_WORDS} of the ${MEASURED} carry spoken math for even one piece of math`,
    );
  });
  it("writes no share picture while the site has no address", () => {
    const meta = siteMeta("");
    expect(meta.metadataBase).toBeUndefined();
    expect(meta.openGraph).toBeUndefined();
    expect(meta.twitter).toBeUndefined();
  });
  it("one address turns the share picture on", () => {
    const meta = siteMeta("https://example.org");
    expect(String(meta.metadataBase)).toBe("https://example.org/");
    expect(meta.openGraph).toMatchObject({ images: [{ url: "/share.png", width: 1200, height: 630 }] });
    expect(meta.twitter).toMatchObject({ card: "summary_large_image" });
  });
  it("share.png is the size the page says and small enough to load", () => {
    const file = readFileSync(path.join(root, "web/public/share.png"));
    expect([file.readUInt32BE(16), file.readUInt32BE(20)]).toEqual([1200, 630]);
    expect(file.length).toBeLessThan(300_000);
  });
});
