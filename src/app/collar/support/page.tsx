import type { Metadata, Viewport } from "next";
import Link from "next/link";
import Email from "../../Email";
import { EMAIL, NAME } from "../../site";
import { Foot, Home, LINK, Page, viewport as collarViewport } from "../collar";

// Collar's support page: the address given to App Store Connect as its support URL. How to reach us, and the few
// things people need to do with the subscription, the coach account and their data. The paths are the app's own
// (Collar's SettingsPage.swift and CoachSignIn.swift): change them here when they change there.

const TITLE = "Collar support";
const DESCRIPTION = "How to reach us, restore or cancel Collar Coach, delete your coach account and export your data.";

export const metadata: Metadata = {
  title: `${TITLE} · ${NAME}`,
  description: DESCRIPTION,
  alternates: { canonical: "/collar/support" },
  openGraph: { url: "/collar/support", title: TITLE, description: DESCRIPTION },
};

export const viewport: Viewport = collarViewport;

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="mt-5 text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

// A place or a button in the app.
function Path({ children }: { children: React.ReactNode }) {
  return <span className="font-medium">{children}</span>;
}

export default function CollarSupport() {
  return (
    <Page>
      <Home />
      <article className="mx-auto flex max-w-[38rem] flex-col gap-3 px-6 pt-6 pb-24 text-[15px] leading-[1.6]">
        <h1 className="mb-4 text-2xl font-semibold tracking-tight text-balance">{TITLE}</h1>

        <p>
          If you have a question or something isn’t working, email <Email address={EMAIL} className={LINK} />.
        </p>

        <Section title="Restore a purchase">
          <p>
            Open the coach with the button at the top right of Today, and sign in with Apple. If you see the plans
            instead of the coach, tap <Path>Restore</Path> below them. Restore looks for the subscription on the Apple
            Account you use for the App Store.
          </p>
        </Section>

        <Section title="Manage or cancel the subscription">
          <p>
            In Collar, open Settings from the gear on Today and go to <Path>Account › Manage Subscription</Path>. You
            can also do this in your iPhone’s Settings app: tap your name, then <Path>Subscriptions</Path>.
          </p>
          <p>
            After you cancel, you keep the coach until the end of the period you’ve paid for. If you’re in the free
            week of the yearly plan, cancel at least 24 hours before it ends so you aren’t charged.
          </p>
          <p>
            Payments and refunds go through Apple. To ask for a refund, go to{" "}
            <a href="https://reportaproblem.apple.com" className={LINK}>
              reportaproblem.apple.com
            </a>
            .
          </p>
        </Section>

        <Section title="Delete your coach account">
          <p>
            Go to <Path>Settings › Account › Delete Account</Path>. This deletes your coach account and everything
            Collar’s server keeps about you. Your workouts stay on your iPhone.
          </p>
          <p>Deleting your account doesn’t cancel your subscription, so cancel it first in Manage Subscription.</p>
        </Section>

        <Section title="Export your data">
          <p>
            Go to <Path>Settings › Export All Data</Path> to get everything you’ve logged and planned in one JSON
            file. You can save it to Files or send it from the share sheet.
          </p>
          <p>
            Collar stores your data on your iPhone, and your iPhone’s backups include it. If you set up a new iPhone
            from a backup, your workouts come with it.
          </p>
        </Section>

        <Section title="Privacy">
          <p>
            The{" "}
            <Link href="/collar/privacy" className={LINK}>
              privacy policy
            </Link>{" "}
            explains what Collar keeps and what it sends.
          </p>
        </Section>

        <div className="mt-16">
          <Foot here="support" />
        </div>
      </article>
    </Page>
  );
}
