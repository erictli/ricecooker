"use client";

import Image from "next/image";
import { useCallback, useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import SteamCanvas from "./SteamCanvas";
import { cycle, initial, programs, type Key } from "./cycle";
import { enableSound, finishSeconds, sound } from "./lidSound";
import points from "./cooker-points.json";
import css from "./Cooker.module.css";

const LAST = 20;
const src = (i: number) => (i ? `/home/lid-${i}.webp` : "/home/cooker.webp");
const skipFrames = () => matchMedia("(prefers-reduced-motion: reduce), (prefers-reduced-data: reduce)").matches;

type Frame = { index: number; image: HTMLImageElement | null };

// WebKit can paint an empty frame when an <img> changes src, even after
// decode(). Keep the server-rendered still until the first complete paint.
function CookerPhoto({ frame, open }: { frame: Frame; open: boolean }) {
  const still = useRef<HTMLImageElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    const { image, index } = frame;
    if (!image) return;
    const photo = still.current!;
    const surface = canvas.current!;
    const ctx = surface.getContext("2d");
    if (!ctx) {
      photo.src = image.src;
      return;
    }
    const paint = (resizeOnly = false) => {
      const size = Math.min(2280, Math.ceil(surface.clientWidth * window.devicePixelRatio));
      if (!size || (resizeOnly && surface.width === size)) return;
      if (surface.width !== size || surface.height !== size) surface.width = surface.height = size;
      // Replace the shadow and transparent surround in the same paint as the lid.
      ctx.globalCompositeOperation = "copy";
      ctx.drawImage(image, 0, 0, size, size);
      photo.style.opacity = "0";
    };
    paint();
    if (index !== 0 && index !== LAST) return;
    const observer = new ResizeObserver(() => paint(true));
    observer.observe(surface);
    return () => observer.disconnect();
  }, [frame]);
  return (
    <>
      <Image
        ref={still}
        src={src(0)}
        fill
        unoptimized
        priority
        draggable={false}
        alt={open ? "Open white rice cooker full of steamed rice" : "White rice cooker with a countdown timer"}
      />
      <canvas ref={canvas} aria-hidden className="absolute inset-0 size-full" />
    </>
  );
}

function useLid(open: boolean, finishing: boolean, press: (key: Key | "finished") => void) {
  const frames = useRef(new Map<number, Promise<HTMLImageElement>>());
  const [frame, setFrame] = useState<Frame>({ index: 0, image: null });
  const position = useRef(0);
  const audio = useRef<AudioContext | null>(null);
  const heated = useRef(false);
  const startedByUser = useRef(false);
  const beep = (start: boolean) => {
    startedByUser.current = start;
    audio.current = enableSound(audio.current);
    sound(audio.current, start ? "cook" : "pause");
  };
  const armSound = (hot: boolean) => {
    audio.current = enableSound(audio.current);
    heated.current = hot;
  };
  useEffect(() => {
    // A tap or key anywhere on the page can unlock the finish tune on mobile.
    const unlock = () => {
      audio.current = enableSound(audio.current);
    };
    window.addEventListener("pointerup", unlock, { once: true });
    window.addEventListener("keydown", unlock, { once: true });
    return () => {
      window.removeEventListener("pointerup", unlock);
      window.removeEventListener("keydown", unlock);
      void audio.current?.close().catch(() => {});
      audio.current = null;
    };
  }, []);

  const load = useCallback((i: number) => {
    const cache = frames.current;
    if (!cache.has(i)) {
      const img = new window.Image();
      img.src = src(i);
      cache.set(
        i,
        img
          .decode()
          .then(() => img)
          .catch(() => {
            cache.delete(i);
            throw new Error("Lid image unavailable");
          }),
      );
    }
    return cache.get(i)!;
  }, []);

  const prepare = useCallback(() => {
    const still = load(LAST);
    if (skipFrames()) return Promise.allSettled([still]);
    return Promise.allSettled(Array.from({ length: LAST + 1 }, (_, i) => load(i)));
  }, [load]);

  useEffect(() => {
    if (!finishing) return;
    heated.current = true;
    void prepare();
    const release = () => press("finished");
    // The page-load demo stays quiet in the background. A cycle explicitly
    // started with Cook should still announce completion after a tab switch.
    const ctx = startedByUser.current || !document.hidden ? enableSound(audio.current) : null;
    if (ctx) audio.current = ctx;
    // Never queue a sound in a blocked context. If the visitor taps during
    // the silent beat, give the tune its full length from that first tap.
    let fallback = window.setTimeout(release, finishSeconds * 1000);
    let tune: AudioBufferSourceNode | undefined;
    const play = () => {
      if (tune || ctx?.state !== "running") return;
      tune = sound(ctx, "finish");
      if (!tune) return;
      tune.onended = release;
      // Keep a backstop for devices that suspend audio during playback.
      clearTimeout(fallback);
      fallback = window.setTimeout(release, finishSeconds * 1000 + 250);
    };
    ctx?.addEventListener("statechange", play);
    play();
    return () => {
      ctx?.removeEventListener("statechange", play);
      clearTimeout(fallback);
      if (tune) {
        tune.onended = null;
        tune.stop();
        tune.disconnect();
      }
    };
  }, [finishing, prepare, press]);

  useEffect(() => {
    let disposed = false,
      raf = 0,
      timeout = 0;
    const from = position.current;
    const to = open ? LAST : 0;
    if (from === to) return;
    const play = (cue: "release" | "stop" | "close") => {
      if (!document.hidden && audio.current?.state === "running") sound(audio.current, cue, heated.current);
    };
    const show = (i: number, image: HTMLImageElement) => {
      if (i === position.current) return;
      position.current = i;
      setFrame({ index: i, image });
    };
    const animate = async () => {
      // Prioritize the still. An unavailable or slow in-between frame
      // should never strand the user with a half-open appliance.
      const reduced = skipFrames();
      const ready = reduced ? null : prepare();
      let target: HTMLImageElement;
      try {
        target = await load(to);
      } catch {
        if (!disposed) press("lid");
        return;
      }
      if (disposed) return;
      const arrive = () => {
        show(to, target);
        play(open ? "stop" : "close");
      };
      if (!ready) {
        play(open ? "release" : "close");
        return show(to, target);
      }
      const complete = await Promise.race([
        ready,
        new Promise<null>((resolve) => {
          timeout = window.setTimeout(() => resolve(null), 450);
        }),
      ]);
      if (disposed) return;
      if (open) play("release");
      if (!complete) return open ? show(to, target) : arrive();
      const start = performance.now();
      const duration = ((open ? 760 : 560) * Math.abs(to - from)) / LAST;
      const draw = (t: number) => {
        const u = Math.min(1, Math.max(0, (t - start) / duration));
        const ease = open ? 1 - (1 - u) ** 2.4 * (1 + 1.85 * u) : u * u * (3 - 2 * u);
        const frame = Math.round(from + ease * (to - from));
        if (frame === to) return arrive();
        const next = complete[frame];
        if (next.status === "fulfilled") show(frame, next.value);
        raf = requestAnimationFrame(draw);
      };
      raf = requestAnimationFrame(draw);
    };
    void animate();
    return () => {
      disposed = true;
      clearTimeout(timeout);
      cancelAnimationFrame(raf);
    };
  }, [open, prepare, press, load]);

  return { frame, prepare, armSound, beep };
}

const digits = ["abcdef", "bc", "abdeg", "abcdg", "bcfg", "acdfg", "acdefg", "abc", "abcdefg", "abcdfg"];
// Mitred ends leave a hairline gap between LCD segments.
const bars = [
  "M.2 .1L1.6 -1.2 8.4 -1.2 9.8 .1 8.35 1.48 1.65 1.48Z",
  "M10.1 .4L11.3 1.6 11.3 9.25 10 10.6 8.65 9.25 8.65 1.82Z",
  "M10 11.4L11.3 12.75 11.3 20.4 10.1 21.6 8.65 20.18 8.65 12.75Z",
  "M.2 21.9L1.65 20.52 8.35 20.52 9.8 21.9 8.4 23.2 1.6 23.2Z",
  "M0 11.4L1.35 12.75 1.35 20.18 -.1 21.6 -1.3 20.4 -1.3 12.75Z",
  "M-.1 .4L1.35 1.82 1.35 9.25 0 10.6 -1.3 9.25 -1.3 1.6Z",
  "M.45 11L1.8 9.65 8.2 9.65 9.55 11 8.2 12.35 1.8 12.35Z",
];

// Blender samples the curved glass in five columns and three rows. Work
// in local 72 × 36 mm coordinates and project each segment separately.
function glass(x: number, y: number) {
  const u = x / 18,
    v = y / 18;
  const i = Math.min(3, Math.floor(u)),
    j = Math.min(1, Math.floor(v));
  const n = i + j * 5;
  const edge = (k: number, axis: number) => {
    const a = points.screen[k][axis],
      b = points.screen[k + 1][axis];
    return a + (b - a) * (u - i);
  };
  return [0, 1].map((axis) => edge(n, axis) * (1 - v + j) + edge(n + 5, axis) * (v - j));
}

const segments = [16.6, 33.6, 47.6].map((x) =>
  bars.map((bar) =>
    bar.replace(/(-?[\d.]+) (-?[\d.]+)/g, (_, a, b) => {
      const pos = glass(x + Number(a) - 0.085 * Number(b), 10.2 + 0.94 * Number(b));
      return pos.map((p) => p.toFixed(3)).join(" ");
    }),
  ),
);

function Display({ seconds, menu, status }: { seconds: number; menu: number; status: string }) {
  const numbers = [Math.floor(seconds / 60), Math.floor(seconds / 10) % 6, seconds % 10];
  const program = menu === 1 ? "Sushi" : programs[menu][0];
  return (
    <g fill="#1a210c" opacity={0.88} style={{ mixBlendMode: "multiply" }}>
      <g fontFamily="Arial, sans-serif" fontSize={6.1} letterSpacing={0.14} fontWeight="bold" textAnchor="middle">
        {[program, status].map((text, i) => {
          const x = i ? 51 : 21;
          const [a, b] = glass(x, 6.8);
          const [c, d] = glass(x + 1, 6.8);
          return (
            <text
              key={i}
              x={a}
              y={b}
              transform={`rotate(${((Math.atan2(d - b, c - a) * 180) / Math.PI).toFixed(3)} ${a} ${b})`}
            >
              {text.toUpperCase()}
            </text>
          );
        })}
      </g>
      {numbers.map((value, d) => (
        <g key={d}>
          {segments[d].map((path, i) => (
            <path key={i} d={path} opacity={digits[value].includes("abcdefg"[i]) ? 1 : 0.046} />
          ))}
        </g>
      ))}
      {[16, 24.6].map((y) => {
        const [cx, cy] = glass(29.1, y);
        return <circle key={y} cx={cx} cy={cy} r={2.6} />;
      })}
    </g>
  );
}

const buttons = ["warm", "reset", "timer", "down", "up", "pre", "cook", "menu"] as const;

// Each cap has its own tangent plane. A global rotation would misplace
// the small keys where the shell rolls away at the sides.
function target(key: (typeof buttons)[number] | "screen" | "catch") {
  const grid = points[key];
  const [x, y] = grid[7];
  const dx = grid[9][0] - grid[5][0],
    dy = grid[9][1] - grid[5][1];
  const ux = grid[12][0] - grid[2][0],
    uy = grid[12][1] - grid[2][1];
  const w = Math.hypot(dx, dy),
    h = Math.hypot(ux, uy);
  const basis = [dx / w, dy / w, ux / h, uy / h].map((v) => v.toFixed(5)).join(",");
  return {
    left: x / 10 + "%",
    top: y / 10 + "%",
    width: (w / 10).toFixed(4) + "%",
    height: (h / 10).toFixed(4) + "%",
    transform: `translate(-50%, -50%) matrix(${basis},0,0)`,
  };
}

const targets = Object.fromEntries(
  [...buttons, "screen" as const, "catch" as const].map((name) => [name, target(name)]),
);

export default function Cooker() {
  const [state, dispatch] = useReducer(cycle, initial);
  const viewer = useRef<HTMLDialogElement>(null);
  const [inspecting, setInspecting] = useState(false);
  const press = useCallback((key: Key | "finished") => dispatch({ key, now: Date.now() }), []);
  const { open, mode, seconds, menu, pre } = state;
  const finishing = mode === "finishing";
  const { frame, prepare, armSound, beep } = useLid(open, finishing, press);
  const cooking = mode === "cooking" && !open;
  const warm = mode === "warm" || finishing;
  const labels = {
    warm: warm ? "Stop keeping warm" : "Keep warm",
    reset: "Reset",
    cook: cooking ? "Pause cooking" : "Start cooking",
    timer: "Next timer preset",
    down: "Subtract 15 seconds",
    up: "Add 15 seconds",
    pre: "Pre-washed rice",
    menu: "Next rice program",
  };
  useEffect(() => {
    if (!cooking) return;
    const tick = () => dispatch({ key: "tick", now: Date.now() });
    tick();
    const timer = setInterval(tick, 250);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [cooking]);

  const lamp = cooking
    ? points.cookLED
    : warm
      ? points.warmLED
      : mode === "paused" || mode === "cooking"
        ? points.timerLED
        : null;
  const status = finishing ? "Done" : warm ? "Keep warm" : cooking ? "Cooking" : mode === "idle" ? "Ready" : "Paused";
  const toggleLid = () => {
    armSound(cooking || warm);
    press("lid");
  };
  const lidLabel = open ? "Close lid" : "Open lid";
  const appliance = (closeUp: boolean) => (
    <div className={closeUp ? css.detail : css.frame} role="group" aria-label="Interactive rice cooker">
      <CookerPhoto frame={frame} open={open} />
      {closeUp === inspecting && (
        <SteamCanvas
          openness={frame.index / LAST}
          heat={mode === "cooking" ? 1 : warm ? 0.52 : mode === "paused" ? 0.18 : 0}
        />
      )}
      <svg aria-hidden className="absolute inset-0 size-full" viewBox="0 0 1000 1000">
        <Display status={status} seconds={seconds} menu={menu} />
        {lamp && (
          <g transform={`translate(${lamp.join(" ")})`}>
            <circle r="6.6" fill="#ff5805" opacity=".31" style={{ filter: "blur(3px)" }} />
            <circle r={warm || cooking ? 3.15 : 2.35} fill="#fa400a" />
            <circle r={warm || cooking ? 2.1 : 1.5} fill="#ffbb43" />
            <circle cx="-.5" cy="-.6" r="1.05" fill="#fffad0" />
          </g>
        )}
      </svg>
      <button
        type="button"
        className={css.latch}
        style={targets.catch}
        aria-expanded={open}
        aria-label={lidLabel}
        aria-busy={frame.index !== (open ? LAST : 0)}
        onPointerEnter={prepare}
        onFocus={prepare}
        onClick={toggleLid}
        title={lidLabel}
      />
      {open && !closeUp && (
        <button
          type="button"
          className={css.raised}
          onClick={toggleLid}
          tabIndex={-1}
          aria-label="Lower lid"
          title={lidLabel}
        />
      )}
      <button
        type="button"
        aria-label={closeUp ? "Exit close-up" : "Enlarge control panel"}
        title={closeUp ? "Exit close-up" : "Enlarge control panel"}
        aria-haspopup={closeUp ? undefined : "dialog"}
        className={css.screen}
        style={targets.screen}
        onClick={() => {
          if (closeUp) viewer.current?.close();
          else {
            setInspecting(true);
            viewer.current?.showModal();
          }
        }}
      />
      {buttons.map((key) => (
        <button
          key={key}
          type="button"
          aria-label={labels[key]}
          title={labels[key]}
          aria-pressed={key === "pre" ? pre : key === "warm" ? warm : undefined}
          className={css.key}
          data-rinsed={key === "pre" && pre ? true : undefined}
          onClick={() => {
            if (key === "cook") beep(!cooking);
            if (key === "reset" && mode !== "idle") beep(false);
            press(key);
          }}
          style={targets[key]}
        />
      ))}
      <span role="status" className="sr-only">
        {open ? "Lid open. " : ""}
        {status}. {programs[menu][0]}
        {pre ? ", pre-washed" : ""}.
      </span>
      <span role="timer" className="sr-only">
        {Math.floor(seconds / 60)} {Math.floor(seconds / 60) === 1 ? "minute" : "minutes"} {seconds % 60}{" "}
        {seconds % 60 === 1 ? "second" : "seconds"} remaining
      </span>
    </div>
  );

  return (
    <div className={css.stage}>
      {appliance(false)}
      <dialog
        ref={viewer}
        className={css.viewer}
        aria-label="Rice cooker close-up"
        onClose={() => setInspecting(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) viewer.current?.close();
        }}
      >
        <button
          className={css.close}
          type="button"
          aria-label="Return to full view"
          onClick={() => viewer.current?.close()}
        >
          <svg aria-hidden width="20" height="20" viewBox="0 0 20 20">
            <path d="m4 4 12 12 M16 4 4 16" stroke="currentColor" strokeWidth="1.5" />
          </svg>
        </button>
        {inspecting && appliance(true)}
      </dialog>
    </div>
  );
}
