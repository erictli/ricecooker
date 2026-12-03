import type { Viewport } from "next";
import Image from "next/image";
import Email from "./Email";
import Ourselves from "./Ourselves";
import { DESCRIPTION, EMAIL, ERIC, ERIC_BIO, ERIC_PROFILES, LEGAL_NAME, NAME, PRODUCTS, SERVICES, SITE } from "./site";
import SteamCanvas from "./SteamCanvas";

// Two blocks of words at the top, and the cooker in the bottom half: a render of it by day, the cooker and its
// shadow alone on a transparent ground (design/blender/cookers.py and home.py), so the page's flat grey is the
// room, with no edge between them; and the steam drawn live over its vent, so it rises and curls without ever
// repeating.

const BG = "#e6e6e6";
// A word that does something: a dotted underline, filled in on hover.
const LINK = "underline decoration-neutral-950/30 decoration-dotted underline-offset-[0.2em] transition-colors hover:decoration-neutral-950";
// The picture, as home.py prints it: its width as a share of the day frame's (the frame the cooker was first shot
// in, which FRAME sizes); its shape; where across it the day frame's middle is, which goes in the middle of the
// page; where the vent is (from the left, from the bottom); and the day frame's height in the picture's heights,
// which is the length the steam's sizes are in.
const PIC = { width: 1.219, aspect: 2.0453, middle: 0.2022, vent: [0.2289, 0.9383], dayH: 1.3423 } as const;
// The day frame's width: by the page's height on a wide screen, wider than a phone.
const FRAME = "min(76dvh, 144vw, 58rem)";
// The steam's canvas runs up from the picture's foot this many times its height, so the plume thins out to
// nothing inside it.
const ROOM = 1.9;
// How far below the page's bottom edge the picture's foot sits: the shadow in front of the cooker runs off it.
const DROP = "5dvh";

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
      <div className="z-10 flex flex-col gap-6 p-6 md:flex-row md:items-start md:justify-between">
        <p className="relative max-w-[22rem]">
          Ricecooker is a product lab and consultancy run by{" "}
          <a href={ERIC} target="_blank" rel="noopener" className={LINK}>
            Eric Li
          </a>
          . We design and build well-crafted software for <Ourselves products={PRODUCTS} className={LINK} /> and
          others.
        </p>
        <p className="text-neutral-950/55 md:text-right">
          <Email address={EMAIL} className="transition-colors hover:text-neutral-950" />
          <br className="md:hidden" />
          <span className="md:absolute md:bottom-6 md:left-6">© {LEGAL_NAME}</span>
        </p>
      </div>

      {/* The picture, its foot just below the bottom of the page and the cooker in the middle; the shadow runs off
          to the right, past a phone's edge. */}
      <div
        className="pointer-events-none absolute left-1/2"
        style={{
          bottom: `calc(-1 * ${DROP})`,
          width: `calc(${FRAME} * ${PIC.width})`,
          aspectRatio: PIC.aspect,
          transform: `translateX(-${PIC.middle * 100}%)`,
        }}
      >
        <Image
          src="/home/cooker.webp"
          alt="A white rice cooker, steam rising from the vent on its lid"
          fill
          priority
          unoptimized // already a small WebP, its see-through edges just so
        />
        <SteamCanvas
          className="absolute inset-x-0 bottom-0 w-full"
          style={{ height: `${ROOM * 100}%` }}
          origin={[PIC.vent[0], PIC.vent[1] / ROOM]}
          unit={PIC.dayH / ROOM}
          base={0.006}
          spread={0.3}
          reach={0.58}
          zoom={5.5}
          strength={1.7}
          shade={0.25}
          scale={0.6}
          speed={0.8}
        />
      </div>
    </main>
  );
}
