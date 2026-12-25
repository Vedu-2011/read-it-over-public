import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/links";
import { sitemapFor } from "@/lib/share";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  return sitemapFor(SITE_URL);
}
