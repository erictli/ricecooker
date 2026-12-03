import type { MetadataRoute } from "next";
import { SITE } from "./site";

// Everyone's welcome, search engines and agents alike.
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/" }, sitemap: `${SITE}/sitemap.xml` };
}
