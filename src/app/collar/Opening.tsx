"use client";

import { useEffect, useRef, useState } from "react";
import { Picture } from "./devices";
import { useStill } from "./live/hooks";

// The page's first picture: a set on the phone and on the watch, and the coach planning the next two weeks. The watch
// logs the set and both go on to the rest, round and round; tapping its Done does it then and there.

const PICTURE = { widths: [1000, 1600, 2400], ratio: 1000 / 2400, sizes: "(min-width: 1200px) 1136px, (min-width: 768px) 100vw, 175vw" };
const SET = "A phone and a watch with Collar open on the same front squat, 235 pounds for 5, and a phone with the coach planning six workouts.";
const REST = "The set logged on the watch is checked off on the phone, and the rest counts down.";

export default function Opening() {
  const [resting, setResting] = useState(false);
  const [seen, setSeen] = useState(false);
  const still = useStill();
  const box = useRef<HTMLDivElement>(null);

  // Only while it's on screen, and never for someone who asked for less motion.
  useEffect(() => {
    if (!box.current) return;
    const watcher = new IntersectionObserver(([entry]) => setSeen(entry.isIntersecting), { threshold: 0.25 });
    watcher.observe(box.current);
    return () => watcher.disconnect();
  }, []);
  useEffect(() => {
    if (still || !seen) return;
    const timer = window.setTimeout(() => setResting(!resting), resting ? 4600 : 3800);
    return () => window.clearTimeout(timer);
  }, [resting, seen, still]);

  return (
    <div className="relative left-1/2 mt-8 w-[175%] -translate-x-1/2 md:w-full">
      <div className="absolute inset-0" style={{ background: "radial-gradient(46% 62% at 50% 52%, #26262a 0%, #17171a 50%, #0c0c0d00 100%)" }} />
      <div ref={box} className="relative" style={{ aspectRatio: `1 / ${PICTURE.ratio}`, maskImage: "linear-gradient(#000 80%, transparent 99%)" }}>
        <Picture {...PICTURE} load="first" name="trio-lift" alt={SET} className="absolute inset-0 w-full" />
        {/* Only what changes is in this one, so nothing under it doubles up. */}
        <Picture
          {...PICTURE}
          load="next"
          name="trio-rest"
          alt=""
          className="pointer-events-none absolute inset-0 w-full transition-opacity duration-500 ease-out"
          style={{ opacity: resting ? 1 : 0 }}
        />
        <button
          type="button"
          onClick={() => setResting(!resting)}
          aria-label={resting ? "Show the set again" : "Done: log the set"}
          className="absolute left-[44.2%] top-[73%] h-[8.6%] w-[11.6%] cursor-pointer rounded-full outline-none focus-visible:ring-2 focus-visible:ring-[#30c27a] focus-visible:ring-offset-2"
        />
      </div>
      <p className="sr-only">{resting ? REST : SET}</p>
    </div>
  );
}
