import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { HAVE_WORDS, MEASURED } from "@/lib/count";
import { PAGES, pageMeta, robotsFor, siteMeta, sitemapFor } from "@/lib/share";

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
  it("each page names its one true address, with the share picture and its own words", () => {
    const meta = pageMeta("https://example.org", "/privacy/", { title: "Privacy" });
    expect(meta).toMatchObject({ title: "Privacy", alternates: { canonical: "https://example.org/privacy/" }, openGraph: { url: "https://example.org/privacy/", images: [{ url: "/share.png" }] } });
    expect(pageMeta("", "/fix/", { title: "x" })).toEqual({ title: "x" });
  });
  it("robots.txt names the sitemap, and the sitemap names every page that exists", () => {
    expect(robotsFor("https://example.org")).toEqual({ rules: { userAgent: "*", allow: "/" }, sitemap: "https://example.org/sitemap.xml" });
    expect(sitemapFor("https://example.org").map((p) => p.url)).toEqual(PAGES.map((p) => `https://example.org${p}`));
    expect([robotsFor("").sitemap, sitemapFor("")]).toEqual([undefined, []]);
    const app = path.join(root, "web/app");
    const built = readdirSync(app, { recursive: true }).map(String).filter((f) => /(^|\/)page\.tsx$/.test(f)).map((f) => `/${f.replace(/page\.tsx$/, "")}`);
    expect([...PAGES].sort()).toEqual(built.sort());
  });
  it("share.png is the size the page says and small enough to load", () => {
    const file = readFileSync(path.join(root, "web/public/share.png"));
    expect([file.readUInt32BE(16), file.readUInt32BE(20)]).toEqual([1200, 630]);
    expect(file.length).toBeLessThan(300_000);
  });
});
