// What the site says about Ricecooker, in one place: the page, its metadata, its structured data and llms.txt
// all read it from here.

export const SITE = "https://www.ricecooker.io";
export const NAME = "Ricecooker";
export const LEGAL_NAME = "Ricecooker, LLC";
export const EMAIL = "hi@ricecooker.io";
// The statement as plain text (the page sets it with links in it).
export const DESCRIPTION =
  "Ricecooker is a product lab and consultancy run by Eric Li. We design and build well-crafted software for ourselves and others.";
// The consultancy, in a line, for search engines and agents.
export const SERVICES = "We design and build apps for companies and nonprofits.";

// Eric, briefly, for search engines and agents; ericli.io (and its llms.txt) has the rest, so this only needs to
// agree with it.
export const ERIC = "https://www.ericli.io";
export const ERIC_BIO =
  "Eric Li is a designer and builder based in Brooklyn, NY. He's the co-founder of Versive and the creator of Scratch, and previously worked at Uber, Bread and J.P. Morgan.";
export const ERIC_PROFILES = [
  { name: "LinkedIn", href: "https://linkedin.com/in/erictli" },
  { name: "X", href: "https://x.com/erictli" },
  { name: "GitHub", href: "https://github.com/erictli" },
];

export type Product = {
  name: string;
  /** What it is, in a few words, for the card. */
  line: string;
  /** What it is in a sentence, for search engines and agents. */
  about: string;
  /** What it runs on. */
  os: string;
  /** Where it lives; without one it is listed but not linked. */
  href?: string;
  status?: string;
  /** Its app icon, square, from public/ (design/app-icons.py makes them). */
  icon?: string;
};

// What we make for ourselves, behind "ourselves" in the statement.
export const PRODUCTS: Product[] = [
  {
    name: "Scratch",
    line: "Offline-first markdown notes",
    about: "An offline-first, open-source markdown notes app for Mac, Windows and Linux. Free, with no account and no cloud.",
    os: "macOS, Windows, Linux",
    href: "https://www.ericli.io/scratch",
    icon: "/apps/scratch.webp",
  },
  {
    name: "Collar",
    line: "Workout coach and tracker",
    about: "A workout coach and tracker for iPhone.",
    os: "iOS",
    // href: "/collar", once its page is up
    status: "Beta",
    icon: "/apps/collar.webp",
  },
];
