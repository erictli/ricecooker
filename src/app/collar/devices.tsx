import type { CSSProperties } from "react";

// Collar's pictures: renders of a phone and two watches (Collar's Design/launch/devices.py), with the app's own screens
// on them, made for the web by design/collar-devices.mjs.

const DIR = "/collar/devices";
const set = (name: string, widths: number[], kind: string) => widths.map((w) => `${DIR}/${name}-${w}.${kind} ${w}w`).join(", ");

export function Picture({
  name,
  widths,
  ratio,
  sizes,
  alt,
  load = "lazy",
  className = "",
  style,
}: {
  name: string;
  widths: number[];
  /** Height over width. */
  ratio: number;
  sizes: string;
  alt: string;
  /** first: on screen when the page opens. next: soon after it, so fetched behind it. lazy: as it comes into view. */
  load?: "first" | "next" | "lazy";
  className?: string;
  style?: CSSProperties;
}) {
  const width = widths[widths.length - 1];
  return (
    <picture>
      <source type="image/avif" srcSet={set(name, widths, "avif")} sizes={sizes} />
      <img
        src={`${DIR}/${name}-${widths[0]}.webp`}
        srcSet={set(name, widths, "webp")}
        sizes={sizes}
        width={width}
        height={Math.round(width * ratio)}
        alt={alt}
        loading={load === "lazy" ? "lazy" : "eager"}
        fetchPriority={load === "first" ? "high" : load === "next" ? "low" : "auto"}
        decoding={load === "first" ? "sync" : "async"}
        draggable={false}
        className={`h-auto max-w-none ${className}`}
        style={style}
      />
    </picture>
  );
}

/** A phone square on. Its body is a render; the screen is the app's own picture laid over it, so it's sharp at any size. */
export function Phone({ screen, alt, sizes, className = "" }: { screen: string; alt: string; sizes: string; className?: string }) {
  return (
    <div className={`collar-rise relative aspect-[1/2] ${className}`}>
      <Picture name="front-phone-silver" widths={[500, 1000]} ratio={2} sizes={sizes} alt="" className="absolute inset-0 w-full" />
      {/* 79 x 158 mm of picture round a screen of 66.6 x 144.8 mm */}
      <div className="absolute left-[7.86%] top-[4.18%] w-[84.29%]">
        <Picture name={`screen-${screen}`} widths={[640, 1000]} ratio={2622 / 1206} sizes={`calc(${sizes} * 0.843)`} alt={alt} className="block w-full" />
      </div>
    </div>
  );
}

/** A phone comes up a little as its panel scrolls in. The browser does it off the main thread, where it can; elsewhere,
    and for someone who asked for less motion, it's simply in place. */
export function Rise() {
  return (
    <style>{`@supports (animation-timeline: view()) { @media (prefers-reduced-motion: no-preference) {
  .collar-rise { animation: collar-rise linear both; animation-timeline: view(); animation-range: entry 0% entry 60% }
  @keyframes collar-rise { from { transform: translateY(56px) } }
} }`}</style>
  );
}
