import type { Metadata, MetadataRoute } from "next";
import { HAVE_WORDS, MEASURED } from "./count";

export const SHARE_TITLE = `${HAVE_WORDS} of ${MEASURED} state math test PDFs have any math in words`;
export const SHARE_TEXT =
  `${HAVE_WORDS} of ${MEASURED} state math test PDFs I checked store words for even one piece of math. ` +
  "Read It Over writes in the words it can, like “four fourths”. Free, and the file stays on your computer.";
/** Made by scripts/site-pictures.mjs. */
export const SHARE_PICTURE = { url: "/share.png", width: 1200, height: 630, alt: `${SHARE_TITLE}. Read It Over writes in what it can, for blind students.` };

/** What a search result, a browser tab and a shared link say. `address` is the site's own (lib/links.ts); empty = no share picture. */
export function siteMeta(address: string): Metadata {
  const words = { title: SHARE_TITLE, description: SHARE_TEXT };
  return {
    title: { default: `${SHARE_TITLE} · Read It Over`, template: "%s · Read It Over" },
    description: SHARE_TEXT,
    ...(address && {
      metadataBase: new URL(address),
      openGraph: { ...words, type: "website", siteName: "Read It Over", images: [SHARE_PICTURE] },
      twitter: { ...words, card: "summary_large_image", images: [SHARE_PICTURE] },
    }),
  };
}

/** Every page a visitor can open. */
export const PAGES = ["/", "/fix/", "/how/", "/privacy/"] as const;

/** One page's own name and words, and its one true address (so a link with extras on the end counts as the same page). */
export function pageMeta(address: string, page: (typeof PAGES)[number], words: { title?: string; description?: string } = {}): Metadata {
  const url = address + page;
  return { ...words, ...(address && { alternates: { canonical: url }, openGraph: { ...siteMeta(address).openGraph, url } }) };
}

export const robotsFor = (address: string): MetadataRoute.Robots => ({ rules: { userAgent: "*", allow: "/" }, ...(address && { sitemap: `${address}/sitemap.xml` }) });

export const sitemapFor = (address: string): MetadataRoute.Sitemap => (address ? PAGES.map((page) => ({ url: address + page })) : []);
