import type { Metadata, Viewport } from "next";
import { NAME, SITE } from "../site";
import { COLLAR, Foot, Get, Home, Icon, LINE, Page, Phone, Poster, Shot, viewport as collarViewport } from "./collar";

// Collar's page: the address given to App Store Connect as its marketing URL. Says only what the app does today
// (Collar's ROADMAP.md, Done): not Apple Health, a Watch app, sync or a web version until they ship, and neither
// the coach's price (owner, 3 Dec 2026) nor its usage limits.
//
// A narrow column, as the privacy policy's, with the app's own screenshots in it: the log, the Lock Screen, after a
// workout, and the coach.

export const metadata: Metadata = {
  title: `${COLLAR} · ${NAME}`,
  description: LINE,
  alternates: { canonical: "/collar" },
  openGraph: { url: "/collar", title: COLLAR, description: LINE },
};

export const viewport: Viewport = collarViewport;

const JSON_LD = {
  "@context": "https://schema.org",
  "@type": "SoftwareApplication",
  name: COLLAR,
  description: LINE,
  operatingSystem: "iOS",
  applicationCategory: "HealthApplication",
  url: `${SITE}/collar`,
  offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  publisher: { "@id": `${SITE}/#org` },
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-4">
      <h2 className="mt-10 text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Two({ children }: { children: React.ReactNode }) {
  return <div className="my-3 grid grid-cols-2 gap-4 sm:gap-6">{children}</div>;
}

export default function Collar() {
  return (
    <Page>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD).replace(/</g, "\\u003c") }}
      />
      <Home />
      <article className="mx-auto flex max-w-[38rem] flex-col gap-4 px-6 pt-6 pb-24 text-[15px] leading-[1.6]">
        <header className="mb-4 flex flex-col gap-1">
          <Icon />
          <h1 className="mt-5 text-2xl font-semibold tracking-tight">{COLLAR}</h1>
          <p>{LINE}</p>
          <Get />
        </header>

        <Two>
          <Phone name="workout" alt="A workout: bench press as a table of sets, the rest timer at the foot" eager />
          <Phone name="detail" alt="A finished workout: what was lifted, the muscles it worked, and a link to it on Strava" eager />
        </Two>

        <Section title="The log">
          <p>
            Each lift in a workout is a table of its sets, next to what you lifted last time. Tap the circle when you
            finish a set and the rest timer starts. The plates to load on each side of the bar are under the next set.
          </p>
          <p>
            Save the workouts you repeat as routines, and put them on days in the Plan tab. History keeps every workout
            you’ve done, and each lift has a page with its estimated max and records.
          </p>
          <Two>
            <Phone name="plan" alt="The Plan tab: this week's workouts on their days" />
            <Phone name="lift" alt="Bench press: estimated max, heaviest and best set, and a chart of the year" />
          </Two>
          <p>The log is free and works without an account. Your workouts are stored on your iPhone.</p>
        </Section>

        <Section title="On the Lock Screen">
          <p>
            While you rest, the timer and your next set are on the Lock Screen and in the Dynamic Island. Tap the ring
            to log that set as planned without unlocking your phone.
          </p>
          <Shot
            name="lock"
            alt="The Lock Screen: two minutes of rest, then bench press, set 2 of 3, 135 × 5, beside a ring"
            width={804}
            height={353}
            className="my-3 rounded-[18px] ring-1 ring-white/[0.09]"
          />
        </Section>

        <Section title="After a workout">
          <p>
            Each workout shows the muscles it worked on a map of the body. You can share it as an image in one of three
            designs.
          </p>
          <div className="my-3 grid grid-cols-3 gap-3 sm:gap-4">
            <Poster name="poster-figures" alt="A workout's lifts drawn as figures, as a shared image" />
            <Poster name="poster-lifts" alt="A workout's lifts and sets listed, as a shared image" />
            <Poster name="poster-body" alt="The muscles a workout worked, as a shared image" />
          </div>
          <p>
            If you connect Strava, each workout is posted there with its sets. When your watch has already posted the
            same workout, Collar adds the sets to it instead of posting it again.
          </p>
        </Section>

        <Section title="Collar Coach">
          <p>
            Collar Coach is a paid subscription that plans your training with Claude. It asks about your goals and
            builds a plan from the workouts you’ve logged. After each workout it reviews what you lifted and adjusts
            the sessions ahead, and you can see each change and undo it. You can also ask it questions, or ask it to
            change the plan for a trip or an injury.
          </p>
          <Two>
            <Phone name="coach" alt="The coach's review of a finished workout, and the two workouts it changed" />
            <Phone name="changes" alt="What the coach changed after a workout: front squat from 235 to 240" />
          </Two>
        </Section>

        <div className="mt-16">
          <Foot here="collar" />
        </div>
      </article>
    </Page>
  );
}
