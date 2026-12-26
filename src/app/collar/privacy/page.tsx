import type { Metadata, Viewport } from "next";
import Email from "../../Email";
import { LEGAL_NAME, NAME } from "../../site";
import { Foot, Home, LINK, MUTED, Page, viewport as collarViewport } from "../collar";

// Collar's privacy policy: the address given to App Store Connect, and linked from the app (Settings and the coach's
// sign-in). It moved here from Collar's coach server on 3 Dec 2026; the server's old /privacy now redirects here.
//
// Keep it true to what the app and its server do, and change the date when it changes. The retention periods are
// the coach server's (Collar's Server/src/retention.ts, which its nightly cleanup enforces): change the two together.

const UPDATED = "25 December 2026";
// Collar's contact: the company's address (since 3 Dec 2026; hi@ericli.io before), which the
// domain's catch-all forwards to the owner.
const CONTACT = "hi@ricecooker.io";
// From retention.ts: idleAccountDays 730, usageDays 400 (also how long a subscription no account holds is kept
// after it ends).
const IDLE = "2 years";
const USAGE = "13 months";

const TITLE = "Collar privacy policy";
const DESCRIPTION = "What Collar, the workout coach and tracker for iPhone, keeps, sends and shares.";

export const metadata: Metadata = {
  title: `${TITLE} · ${NAME}`,
  description: DESCRIPTION,
  alternates: { canonical: "/collar/privacy" },
  openGraph: { url: "/collar/privacy", title: TITLE, description: DESCRIPTION },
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

function List({ children }: { children: React.ReactNode }) {
  return <ul className="flex list-disc flex-col gap-2 pl-5">{children}</ul>;
}

export default function CollarPrivacy() {
  return (
    <Page>
      <Home />
      <article className="mx-auto flex max-w-[38rem] flex-col gap-3 px-6 pt-6 pb-24 text-[15px] leading-[1.6]">
        <h1 className="text-2xl font-semibold tracking-tight text-balance">{TITLE}</h1>
        <p className={`mb-4 ${MUTED}`}>Updated {UPDATED}</p>

        <p>
          Collar is a lifting log with a coach, made by {LEGAL_NAME} (“we”). Logging works without an account, and
          what you log stays on your iPhone. The coach is optional. When you use it, what it needs to reply goes to
          Anthropic, the company that makes Claude, through our server.
        </p>

        <Section title="On your iPhone">
          <p>
            Your workouts, routines, plan, notes, settings and coach conversations, including photos you’ve sent the
            coach, are kept on your iPhone in Collar’s own storage. We don’t receive them unless you use the coach,
            or share an export yourself. They stay until you delete them or the app. Your iPhone’s own backups (to
            iCloud or a computer) can include them, as they do for other apps; your Apple settings decide that.
          </p>
        </Section>

        <Section title="When you use the coach">
          <p>
            The coach asks you to sign in with Apple the first time you open it, and says what it sends before it
            sends anything. Each time you ask it something, or it reviews a workout you finished, Collar sends
            Anthropic what it needs to reply:
          </p>
          <List>
            <li>your message, and any photos you add to it;</li>
            <li>your training: your plan, recent workouts, routines and lifts;</li>
            <li>
              if you allow Apple Health: your last week’s other workouts there (such as runs and rides), your latest
              body weight, and the heart rate of your Collar workouts;
            </li>
            <li>what you’ve told the coach about yourself, such as your goals, your gym and any injuries;</li>
            <li>the conversation so far.</li>
          </List>
          <p>
            These go through our server, which passes them to Anthropic’s API and the reply back to you. The server
            doesn’t store them, and its logs never include them.
          </p>
          <p>
            What you tell the coach about injuries or pain is health information. It’s used only to reply to you,
            never for advertising, and never shared for any other purpose.
          </p>
          <p>
            Anthropic doesn’t train its models on data sent through its API, and deletes it within 30 days, except
            where it has to keep it longer under its usage policy or the law. See{" "}
            <a
              href="https://privacy.claude.com/en/articles/7996885-how-does-anthropic-process-data-sent-through-the-api"
              className={LINK}
            >
              how Anthropic handles API data
            </a>
            .
          </p>
        </Section>

        <Section title="Apple Health">
          <p>
            Collar asks to use Apple Health when you start your first workout, and you choose what it may read and
            write. While a workout is in progress, Collar reads your heart rate from an Apple Watch, AirPods or
            Powerbeats, and shows it on the workout screen. The finished workout is saved to Health with its heart
            rate and energy, and its average and peak heart rate are kept with the workout on your iPhone.
          </p>
          <p>
            Collar also reads the workouts other apps saved to Health in the last year, such as runs and rides, and
            your latest body weight. It keeps a copy of them on your iPhone, left out of your iPhone’s backups, to
            show them in your history and so the coach can plan around them. The coach gets only the last week’s,
            only after you’ve agreed to what it sends, and only when you use it. Nothing from Apple Health is used for advertising, sold, or
            shared for any other purpose. You can change what Collar may use in the Health app, under Sharing, at
            any time.
          </p>
        </Section>

        <Section title="Watches and heart-rate straps">
          <p>
            Collar for Apple Watch shows the workout you’re doing on your iPhone and sends back the sets you log. The
            two talk to each other directly, and nothing passes through our server.
          </p>
          <p>
            You can also connect a Garmin or a heart-rate strap over Bluetooth, in Settings. Collar reads only your
            heart rate from it, and only during a workout. You see it on the
            workout screen. It’s saved to Apple Health if you allow that, and Collar keeps the average and peak with the
            workout. Collar remembers the name of what you connected until you remove it.
          </p>
        </Section>

        <Section title="When you connect Strava">
          <p>
            Connecting Strava is optional, in Settings. Once it’s connected, each workout you finish goes to your
            Strava account with its lifts and sets, and its heart rate and energy if they were measured.
            Collar only posts to Strava: it doesn’t read your Strava activities, and nothing from Strava goes to the
            coach or to Anthropic. Collar keeps the id of the Strava activity each workout went to, for its “View on
            Strava” link.
          </p>
          <p>
            Your Strava sign-in is kept in your iPhone’s keychain. Our server passes it between Collar and Strava
            when you connect and when it’s renewed, and keeps nothing. You can stop posting or disconnect in
            Settings, or disconnect in Strava’s own settings, at any time.
          </p>
        </Section>

        <Section title="What our server keeps, and for how long">
          <List>
            <li>
              <strong className="font-semibold">Your account:</strong> an account id, the id Apple gives Collar for
              your Apple ID, the email address Apple shares (often a private relay address that hides yours), the
              invite code you used, your allowance, and when you last used the coach. Kept until you delete your
              account, or deleted after {IDLE} without using the coach.
            </li>
            <li>
              <strong className="font-semibold">Your subscription,</strong> if you have one, as the App Store reports
              it: the plan, whether it’s in its free week, when the current period started and ends, whether it was
              refunded, and the App Store’s id for it. Never your payment details, which only Apple has. Kept with
              your account; one that no account holds is deleted {USAGE} after it ends.
            </li>
            <li>
              <strong className="font-semibold">Each request to the coach:</strong> when it was made, the model, how
              many tokens it used and what it cost. Never what was said. Kept for {USAGE}, to apply your allowance
              and to keep track of what the coach costs to run.
            </li>
            <li>
              <strong className="font-semibold">Sign-in tokens:</strong> stored only as one-way hashes, and deleted
              once they expire (within 60 days).
            </li>
            <li>
              <strong className="font-semibold">App Attest keys:</strong> the public half of a key Collar makes on
              your iPhone and Apple vouches for, so our server can tell requests to the coach come from Collar. One
              for each install, kept with your account.
            </li>
            <li>
              <strong className="font-semibold">Logs:</strong> the server’s logs carry these ids and counts only, and
              are deleted after 7 days.
            </li>
          </List>
        </Section>

        <Section title="Who handles it">
          <List>
            <li>
              Apple, to sign you in with Sign in with Apple, to vouch that the coach’s requests come from Collar, and
              to sell and bill the coach’s subscription.
            </li>
            <li>Cloudflare, which runs our server and its database.</li>
            <li>Anthropic, which runs Claude, the model the coach uses.</li>
            <li>Strava, if you connect it, to post your workouts.</li>
          </List>
          <p>
            Each handles your data only to provide its part of the service. Your data may be processed in the United
            States and in other countries where these companies run their services.
          </p>
        </Section>

        <Section title="Why we use it">
          <p>
            If you’re in the EU, the UK or somewhere with similar laws: we use your data to provide the coach you’ve
            asked for, and to honour your subscription; with your agreement, given when you sign in or continue after the app says what it sends; and,
            for your account and request records, in our legitimate interest in running the service fairly and
            securely (allowances, preventing abuse). You can stop at any time by not using the coach or by deleting
            your account.
          </p>
        </Section>

        <Section title="What we don’t do">
          <p>
            No ads, no tracking across apps or websites, and no analytics. We don’t sell your personal information or
            share it for advertising, and we don’t use it for anything not described here. If we ever want to use
            your data in a new way, we’ll ask first.
          </p>
        </Section>

        <Section title="Your choices and rights">
          <List>
            <li>
              <strong className="font-semibold">A copy:</strong> Settings › Export All Data gives you everything on
              your iPhone. For what our server keeps, write to us.
            </li>
            <li>
              <strong className="font-semibold">Deleting:</strong> in Collar, open Settings › Account and choose
              Delete Account. That deletes your account and everything our server keeps about you, and ends Collar’s
              Sign in with Apple. It doesn’t cancel a subscription: cancel that in Settings › Account › Manage
              Subscription, or in your Apple ID’s subscriptions. What’s on your iPhone stays until you delete the app. You can also stop using Sign
              in with Apple for Collar in your Apple ID’s settings, which signs you out of the coach.
            </li>
            <li>
              Depending on where you live, you may have the right to access, correct, delete or move your data, to
              object to or limit how it’s used, and to complain to your local data protection authority. Write to us
              and we’ll reply within 30 days.
            </li>
          </List>
        </Section>

        <Section title="Security">
          <p>
            Connections to our server are encrypted. The key that lets the server use Claude is kept only on the
            server, never on phones. Sign-in tokens are short-lived. No system is perfectly secure; if something
            happens that affects your data, we’ll tell you.
          </p>
        </Section>

        <Section title="Children">
          <p>
            Collar isn’t meant for children under 13, and we don’t knowingly collect their data. If you think a child
            has used the coach, write to us and we’ll delete the account.
          </p>
        </Section>

        <Section title="Changes and questions">
          <p>
            If this policy changes, the date at the top will change with it. Questions or requests: {LEGAL_NAME}.
            Write to <Email address={CONTACT} className={LINK} />.
          </p>
        </Section>

        <div className="mt-16">
          <Foot here="privacy" />
        </div>
      </article>
    </Page>
  );
}
