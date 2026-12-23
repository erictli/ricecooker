import type { Viewport } from "next";
import Analytics from "./Analytics";
import Cooker from "./Cooker";
import cookerStyles from "./Cooker.module.css";
import Email from "./Email";
import Ourselves from "./Ourselves";
import { DESCRIPTION, EMAIL, ERIC, ERIC_BIO, ERIC_PROFILES, LEGAL_NAME, NAME, PRODUCTS, SERVICES, SITE } from "./site";

const BG = "#f8f7f4";
// A word that does something: a dotted underline, filled in on hover.
const LINK =
  "underline decoration-neutral-950/30 decoration-dotted underline-offset-[0.2em] transition-colors hover:decoration-neutral-950";

export const viewport: Viewport = { themeColor: BG };

// Who we are and what we make, for search engines and agents reading the page.
const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${SITE}/#org`,
      name: NAME,
      legalName: LEGAL_NAME,
      url: SITE,
      email: EMAIL,
      description: DESCRIPTION,
      makesOffer: {
        "@type": "Offer",
        itemOffered: { "@type": "Service", name: "App design and development", description: SERVICES },
      },
      founder: {
        "@type": "Person",
        name: "Eric Li",
        url: ERIC,
        description: ERIC_BIO,
        sameAs: ERIC_PROFILES.map((p) => p.href),
      },
    },
    ...PRODUCTS.map((p) => ({
      "@type": "SoftwareApplication",
      name: p.name,
      description: p.about,
      operatingSystem: p.os,
      ...(p.href && { url: new URL(p.href, SITE).href }),
      publisher: { "@id": `${SITE}/#org` },
    })),
  ],
};

export default function Home() {
  return (
    <main
      className="relative flex min-h-dvh flex-col overflow-hidden text-sm leading-[1.5] text-neutral-950"
      style={{ backgroundColor: BG }}
    >
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD).replace(/</g, "\\u003c") }}
      />
      <h1 className="sr-only">{NAME}</h1>
      {/* The words, over the picture (a flex item takes a z-index as it is, so the © line can still be placed
          against the page rather than this row). On a phone the © line sits under the email; on a wider screen it
          goes to the bottom left corner, clear of the cooker, which on a phone it would run into. */}
      <div
        className={`${cookerStyles.intro} z-10 flex flex-col gap-5 p-6 md:p-8 md:flex-row md:items-start md:justify-between`}
      >
        <p className="relative max-w-[22rem]">
          Ricecooker is a product lab and consultancy run by{" "}
          <a href={ERIC} target="_blank" rel="noopener" className={LINK}>
            Eric Li
          </a>
          . We design and build well-crafted software for <Ourselves products={PRODUCTS} className={LINK} /> and others.
        </p>
        <p className="text-neutral-950/55 md:text-right">
          <Email address={EMAIL} className="transition-colors hover:text-neutral-950" />
          <br className="md:hidden" />
          <span className="md:absolute md:bottom-8 md:left-8">© {LEGAL_NAME}</span>
        </p>
      </div>

      <Cooker />
      <Analytics />
    </main>
  );
}
