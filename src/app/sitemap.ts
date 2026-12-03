import type { MetadataRoute } from "next";
import { SITE } from "./site";

export default function sitemap(): MetadataRoute.Sitemap {
  return [{ url: SITE }, { url: `${SITE}/collar/privacy` }];
}
