"use client";

import type { PostHog } from "posthog-js";
import { useEffect } from "react";

const KEY = process.env.NEXT_PUBLIC_POSTHOG_KEY;
const HOST = process.env.NEXT_PUBLIC_POSTHOG_HOST;
let client: Promise<PostHog> | undefined;

// Visits to the home page and what gets clicked there, in PostHog (the same project as ericli.io, told apart by
// `site`). It belongs to the home page rather than the layout because Collar's privacy policy promises no
// analytics, and Collar's pages are on this site too: the check on the path keeps it quiet if someone goes on to them.
export default function Analytics() {
  useEffect(() => {
    if (!KEY) return;
    client ??= import("posthog-js").then(({ default: posthog }) => {
      posthog.init(KEY, {
        api_host: HOST,
        defaults: "2026-01-30",
        persistence: "localStorage",
        person_profiles: "identified_only",
        capture_pageview: false,
        disable_session_recording: true,
        disable_surveys: true,
        advanced_disable_flags: true,
        disable_external_dependency_loading: true,
        before_send: (event) => {
          if (!event || location.pathname !== "/") return null;
          event.properties.site = "ricecooker";
          return event;
        },
      });
      return posthog;
    });
    client.then((posthog) => posthog.capture("$pageview")).catch(() => {});
  }, []);
  return null;
}
