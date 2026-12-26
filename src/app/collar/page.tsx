import type { Metadata } from "next";
import Link from "next/link";
import { NAME, SITE } from "../site";
import { APP_STORE, COLLAR, Foot, LINE, Page, viewport as collarViewport } from "./collar";
import { Phone, Picture, Rise } from "./devices";
import Bell from "./Bell";
import Opening from "./Opening";

// Collar's page: the address given to App Store Connect as its marketing URL. Says only what the app does today
// (Collar's ROADMAP.md, Done), and neither the coach's price (owner, 3 Dec 2026) nor its usage limits. Collar for
// Garmin isn't in Garmin's store yet, so it's "coming".
//
// A dark studio (owner, 25 Dec 2026, over a white and a full-colour one): the log and the coach first, in the words
// and in the picture, then a panel for each, then the watches. The rest is a short list.

export const metadata: Metadata = {
  title: `${COLLAR} · ${NAME}`,
  description: LINE,
  alternates: { canonical: "/collar" },
  openGraph: { url: "/collar", title: COLLAR, description: LINE },
};

export const viewport = collarViewport;

const JSON_LD = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: COLLAR,
  description: LINE,
  operatingSystem: "iOS, watchOS",
  applicationCategory: "HealthApplication",
  url: `${SITE}/collar`,
  offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  publisher: { "@id": `${SITE}/#org` },
};

const REST: [string, string][] = [
  ["Progress", "Your estimated max on every lift, charted since you started."],
  ["180 lifts", "Each one has pictures and short steps to follow."],
  ["Lock Screen", "Check your rest and log the next set without unlocking."],
  ["Routines", "Save the workouts you repeat and pick the days you do them."],
  ["Apple Health and Strava", "Send finished workouts to either one, or both."],
  ["No account", "Your workouts are saved on your iPhone."],
];

const SOFT = "text-[#9a9a9f]";
const CARD = "relative overflow-hidden rounded-[28px] bg-[#161618]";
const glow = (at: string) => ({ background: `radial-gradient(${at}, #323237 0%, #1c1c1f 58%, #161618 100%)` });

function Words({ title, className = "", children }: { title: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={className}>
      <h2 className="text-balance text-[26px] font-medium leading-[1.15] tracking-[-0.022em] sm:text-[32px]">{title}</h2>
      <p className={`mt-3 text-pretty text-[17px] leading-[1.5] tracking-[-0.006em] ${SOFT}`}>{children}</p>
    </div>
  );
}

/** Where to get it: the App Store once Collar's there. Until then there's nothing to press, so it's a label. */
function Store({ className = "" }: { className?: string }) {
  const look = `inline-flex h-11 items-center rounded-full px-5 text-[15px] font-medium ${className}`;
  return APP_STORE ? (
    <a href={APP_STORE} className={`${look} bg-[#f3f3f4] text-[#0c0c0d] transition-opacity hover:opacity-85`}>
      Download on the App Store
    </a>
  ) : (
    <span className={`${look} bg-white/[0.1] text-white/85`}>Coming soon to the App Store</span>
  );
}

export default function Collar() {
  return (
    <Page>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD).replace(/</g, "\\u003c") }} />
      <Rise />
      <div className="mx-auto max-w-[1200px] overflow-x-clip px-4 sm:px-8">
        <nav className="flex h-[72px] items-center justify-between text-[15px]">
          <Link href="/collar" className="flex items-center gap-2.5 font-medium">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/collar/icon.webp" alt="" width={192} height={192} className="size-7 rounded-[23%]" />
            {COLLAR}
          </Link>
          <Link href="/collar/support" className={`${SOFT} transition-colors hover:text-white`}>
            Support
          </Link>
        </nav>

        <header className="flex flex-col items-center pt-7 text-center">
          <h1 className="text-balance text-[42px] font-medium leading-[1.03] tracking-[-0.038em] sm:max-w-[14ch] sm:text-[64px]">
            A lifting log with a coach built in
          </h1>
          <p className={`mt-5 text-balance text-[18px] leading-[1.45] tracking-[-0.01em] ${SOFT}`}>
            Log your sets on iPhone or Apple&nbsp;Watch. <br className="hidden sm:block" />
            The coach writes your plan and changes it as you go.
          </p>
          <Store className="mt-7" />
        </header>
        <Opening />

        <div className="mt-8 grid gap-5 md:grid-cols-2">
          <section className={`${CARD} flex flex-col`} style={glow("60% 50% at 50% 26%")}>
            {/* Close up: the lower two thirds, faded in at the top wherever that falls. */}
            <div className="relative min-h-[min(114vw,536px)] flex-1 md:min-h-[430px]" style={{ maskImage: "linear-gradient(transparent, #000 64px)" }}>
              <div className="absolute bottom-0 left-1/2 w-[86%] max-w-[395px] -translate-x-1/2">
                <Phone screen="rest" alt="A front squat in Collar with two sets checked off, last time’s weight and reps beside each set, and the rest counting down." sizes="395px" className="w-full" />
              </div>
            </div>
            <Words title="Log a set in one tap" className="p-7 sm:p-12 sm:pt-10">
              Your weight and reps are filled in, with last time’s beside them and the plates to load. Tap the circle and your rest starts.
            </Words>
          </section>
          <section className={`${CARD} flex flex-col items-center`} style={glow("60% 50% at 50% 78%")}>
            <Bell className="ml-5 mt-6 w-[84px] self-start sm:ml-10 sm:mt-10" />
            <Words title="Tell it your goal, get a plan" className="w-full p-7 pt-4 sm:p-12 sm:pb-10 sm:pt-5">
              Answer a few questions and the coach plans your first two weeks. Ask it for a change any time. It runs on Claude and needs a subscription. Everything else is free.
            </Words>
            <div className="h-[400px] sm:h-[452px]">
              <Phone screen="plan" alt="The plan in Collar: today’s full-body workout with the coach’s note on it, and Sunday’s after it." sizes="350px" className="w-[306px] sm:w-[350px] md:max-w-[30vw]" />
            </div>
          </section>
        </div>

        <section className={`${CARD} mt-5 grid md:grid-cols-[1fr_1.4fr] md:items-center`} style={glow("45% 70% at 70% 60%")}>
          <Words title="See how it went" className="p-7 sm:p-12 md:pr-9">
            Each workout ends with what you lifted, the muscles you worked, your records, and how every lift compares with last time. The coach tells you what it noticed, and changes your next workout if it needs to.
          </Words>
          {/* On a phone, only the first: it has the numbers, the muscles and the coach's note. */}
          <div className="relative h-[526px] overflow-hidden md:h-auto md:aspect-[663/578]">
            <div className="absolute left-1/2 w-[306px] -translate-x-1/2 md:left-0 md:top-[9%] md:w-[46%] md:translate-x-0">
              <Phone screen="done" alt="A finished workout in Collar: 12,920 pounds lifted, 17 sets and 1 record, the muscles it worked, and the coach’s note on it." sizes="306px" className="w-full" />
            </div>
            <div className="absolute left-[49%] top-[20%] hidden w-[46%] md:block">
              <Phone screen="lifts" alt="Its five lifts, each against last time, with the bench press the heaviest yet." sizes="306px" className="w-full" />
            </div>
          </div>
        </section>

        <section className={`${CARD} mt-5 grid items-end md:grid-cols-[1.35fr_1fr]`} style={glow("45% 60% at 32% 55%")}>
          <Picture
            name="wrists-night"
            widths={[900, 1500]}
            ratio={1400 / 2400}
            sizes="(min-width: 1200px) 660px, 100vw"
            alt="An Apple Watch and a Garmin with Collar open, both counting down a rest at 128 beats a minute."
            className="block w-full pt-4 md:pt-7"
          />
          <Words title="Leave your phone in your bag" className="p-7 pt-2 sm:p-12 sm:pl-4">
            Start a workout, log sets and time your rest from an Apple Watch. Collar for Garmin is coming. For now, a Garmin or a chest strap can send Collar your heart rate.
          </Words>
        </section>

        <dl className="grid gap-x-10 gap-y-9 px-7 py-20 sm:grid-cols-2 sm:px-12 sm:py-24 lg:grid-cols-3">
          {REST.map(([name, line]) => (
            <div key={name}>
              <dt className="text-[17px] font-medium tracking-[-0.01em]">{name}</dt>
              <dd className={`mt-1 max-w-[20rem] text-pretty text-[17px] leading-[1.5] tracking-[-0.006em] ${SOFT}`}>{line}</dd>
            </div>
          ))}
        </dl>
        <div className="border-t border-white/10 py-8">
          <Foot here="collar" />
        </div>
      </div>
    </Page>
  );
}
