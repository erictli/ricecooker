import type { Viewport } from "next";
import Link from "next/link";
import Email from "../Email";
import { EMAIL, LEGAL_NAME, NAME } from "../site";

// What Collar's pages share (the page, its support page and its privacy policy): its words, its colours and its foot.
// The pages are dark, whatever the reader's appearance (owner, 3 Dec 2026).

export const COLLAR = "Collar";
export const LINE = "A lifting log for iPhone and Apple Watch, with a coach built in.";
// Collar's App Store page: set it once Collar is out, and the pages link it.
export const APP_STORE: string | undefined = undefined;

// The app's own near-black.
export const BG = "#0c0c0d";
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
