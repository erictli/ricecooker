import type { Viewport } from "next";
import Link from "next/link";
import Email from "../Email";
import { EMAIL, LEGAL_NAME, NAME } from "../site";

// What Collar's pages share (the page, its support page and its privacy policy): its words, its colours, its
// pictures and its foot. The pages are dark, whatever the reader's appearance (owner, 3 Dec 2026); the pictures are
// the app's own dark screenshots, made by design/collar-screens.py into public/collar/.

export const COLLAR = "Collar";
export const LINE = "A lifting log for iPhone, with an optional coach.";
// Collar's App Store page: set it once Collar is out, and the pages link it.
export const APP_STORE: string | undefined = undefined;

// The app icon's dark fill (Collar's AppIcon.icon), so the icon is its C on the page.
export const BG = "#1b1b1c";
export const viewport: Viewport = { colorScheme: "dark", themeColor: BG };

// As the home page's: a dotted underline, filled in on hover.
export const LINK =
  "underline decoration-white/30 decoration-dotted underline-offset-[0.2em] transition-colors hover:decoration-white";
export const MUTED = "text-white/50";
const QUIET_LINK = "transition-colors hover:text-white";

// The page, and the room past its ends (an overscroll) in its colour: globals.css gives the body the home page's
// grey.
export function Page({ children }: { children: React.ReactNode }) {
  return (
    <main className="min-h-dvh text-neutral-100" style={{ backgroundColor: BG }}>
      <style>{`body { background: ${BG} }`}</style>
      {children}
    </main>
  );
}

// Back to Ricecooker, top left.
export function Home() {
  return (
    <div className="p-6 text-sm leading-[1.5]">
      <Link href="/" className={LINK}>
        {NAME}
      </Link>
    </div>
  );
}

// A picture from public/collar/, as a plain img: they're already small WebPs.
export function Shot({
  name,
  alt,
  width,
  height,
  eager,
  className = "",
}: {
  name: string;
  alt: string;
  width: number;
  height: number;
  eager?: boolean;
  className?: string;
}) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={`/collar/${name}.webp`}
      alt={alt}
      width={width}
      height={height}
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      className={`block h-auto w-full ${className}`}
    />
  );
}

// An iPhone screenshot, its corners rounded as the screen's are (55 of 402 points across, 874 down), with a faint
// edge, since the app's black is darker than the page.
export function Phone({ name, alt, eager }: { name: string; alt: string; eager?: boolean }) {
  return (
    <Shot
      name={name}
      alt={alt}
      width={804}
      height={1748}
      eager={eager}
      className="rounded-[13.7%/6.3%] ring-1 ring-white/[0.09]"
    />
  );
}

// A share poster, as the app renders it (portrait, 4:5), square-cornered like a print.
export function Poster({ name, alt }: { name: string; alt: string }) {
  return <Shot name={name} alt={alt} width={720} height={900} className="ring-1 ring-white/[0.08]" />;
}

// The app icon, rounded as iOS masks it, with an edge: its fill is the page's.
export function Icon({ size = 64 }: { size?: number }) {
  return (
    <div style={{ width: size, height: size }}>
      <Shot name="icon" alt="" width={192} height={192} eager className="rounded-[22.5%] ring-1 ring-white/15" />
    </div>
  );
}

// Where to get it: the App Store once Collar's there.
export function Get() {
  return APP_STORE ? (
    <a href={APP_STORE} className={LINK}>
      Download on the App Store
    </a>
  ) : (
    <span className={MUTED}>Coming soon to the App Store</span>
  );
}

// The foot of Collar's pages: the other pages, the address, the company.
export function Foot({ here }: { here: "collar" | "support" | "privacy" }) {
  return (
    <footer className={`flex flex-wrap gap-x-5 gap-y-1 text-sm leading-[1.5] ${MUTED}`}>
      {here !== "collar" && (
        <Link href="/collar" className={QUIET_LINK}>
          {COLLAR}
        </Link>
      )}
      {here !== "support" && (
        <Link href="/collar/support" className={QUIET_LINK}>
          Support
        </Link>
      )}
      {here !== "privacy" && (
        <Link href="/collar/privacy" className={QUIET_LINK}>
          Privacy
        </Link>
      )}
      <Email address={EMAIL} className={QUIET_LINK} />
      <span>© {LEGAL_NAME}</span>
    </footer>
  );
}
