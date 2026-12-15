"use client";

import Image from "next/image";
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import SteamCanvas from "./SteamCanvas";
import { cycle, initial, programs, type Key } from "./cycle";
import { enableSound, sound } from "./lidSound";
import points from "./cooker-points.json";
import css from "./Cooker.module.css";

const LAST = 20;
const src = (i: number) => (i ? `/home/lid-${i}.webp` : "/home/cooker.webp");
const skipFrames = () => matchMedia("(prefers-reduced-motion: reduce), (prefers-reduced-data: reduce)").matches;

// The camera stays locked through the swing. Each frame includes its own
// contact shadows and reflections, so only one should be visible at a time.
function useLid(open: boolean, failed: () => void) {
  const frames = useRef(new Map<number, Promise<HTMLImageElement>>());
  const [frame, setFrame] = useState(0);
  const position = useRef(0);
  const audio = useRef<AudioContext | null>(null);
  const heated = useRef(false);
  // Audio starts on a deliberate button press, never on load or a timer tick.
  const beep = (start: boolean) => {
    audio.current = enableSound(audio.current);
    sound(audio.current, start ? "cook" : "pause");
  };
  const armSound = (hot: boolean) => {
    audio.current = enableSound(audio.current);
    heated.current = hot;
  };
  useEffect(
    () => () => {
      void audio.current?.close().catch(() => {});
      audio.current = null;
    },
    [],
  );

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
    const ids = skipFrames() ? [LAST] : [LAST, ...Array.from({ length: LAST - 1 }, (_, i) => i + 1)];
    return Promise.allSettled(ids.map(load));
  }, [load]);

  useEffect(() => {
    let disposed = false,
      raf = 0,
      timeout = 0;
    const from = position.current;
    const to = open ? LAST : 0;
    if (from === to) return;
    const show = (i: number) => {
      position.current = i;
      setFrame(i);
    };
    const arrive = () => {
      show(to);
      sound(audio.current, open ? "stop" : "close");
    };
    const animate = async () => {
      // Prioritize the still. An unavailable or slow in-between frame
      // should never strand the user with a half-open appliance.
      const ready = prepare();
      try {
        await load(to);
      } catch {
        if (!disposed) failed();
        return;
      }
      if (disposed) return;
      if (skipFrames()) {
        if (open) sound(audio.current, "release", heated.current);
        else sound(audio.current, "close");
        return show(to);
      }
      const complete = await Promise.race([
        ready.then((frames) => frames.every((r) => r.status === "fulfilled")),
        new Promise<boolean>((resolve) => {
          timeout = window.setTimeout(() => resolve(false), 450);
        }),
      ]);
      if (disposed) return;
      if (open) sound(audio.current, "release", heated.current);
      if (!complete) return open ? show(to) : arrive();
      const start = performance.now();
      const duration = ((open ? 760 : 560) * Math.abs(to - from)) / LAST;
      const draw = (t: number) => {
        const u = Math.min(1, Math.max(0, (t - start) / duration));
        const ease = open ? 1 - (1 - u) ** 2.4 * (1 + 1.85 * u) : u * u * (3 - 2 * u);
        const frame = Math.round(from + ease * (to - from));
        if (frame === to) return arrive();
        show(frame);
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
  }, [open, prepare, failed, load]);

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
  const press = useCallback((key: Key) => dispatch({ key, now: Date.now() }), []);
  const failed = useCallback(() => press("lid"), [press]);
  const { frame, prepare, armSound, beep } = useLid(state.open, failed);
  const { open, mode, seconds, menu, pre } = state;
  const cooking = mode === "cooking" && !open;
  const warm = mode === "warm";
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
  const status = warm ? "Keep warm" : cooking ? "Cooking" : mode === "idle" ? "Ready" : "Paused";
  const toggleLid = () => {
    armSound(cooking || warm);
    press("lid");
  };
  const lidLabel = open ? "Close lid" : "Open lid";
  const appliance = (closeUp: boolean) => (
    <div className={closeUp ? css.detail : css.frame} role="group" aria-label="Interactive rice cooker">
      <Image
        src={src(frame)}
        fill
        unoptimized
        priority={frame === 0}
        draggable={false}
        alt={open ? "Open white rice cooker full of steamed rice" : "White rice cooker with a countdown timer"}
      />
      {closeUp === inspecting && (
        <SteamCanvas
          openness={frame / LAST}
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
        aria-busy={frame !== (open ? LAST : 0)}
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
