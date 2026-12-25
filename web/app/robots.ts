import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/links";
import { robotsFor } from "@/lib/share";

export const dynamic = "force-static";

export default function robots(): MetadataRoute.Robots {
  return robotsFor(SITE_URL);
}
