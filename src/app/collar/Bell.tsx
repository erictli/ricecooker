"use client";

import { useEffect, useRef } from "react";
import { bell, REST, VIEW, type Pose } from "./live/bell";
import { useStill } from "./live/hooks";

const ease = (g: number, a: number, b: number) => {
  const p = Math.min(1, Math.max(0, (g - a) / (b - a)));
  return p * p * (3 - 2 * p);
};

/** How open its eyes are at `t` seconds, as in the app: a blink about every four seconds, a double one now and then. */
function blink(t: number) {
  const g = t % 4.2;
  const long = t % 16.8;
  if (g < 0.14) return Math.max(0.08, Math.abs(g - 0.07) / 0.07);
  if (long > 4.2 && long < 4.48) return Math.max(0.08, Math.abs(long - 4.34) / 0.14);
  return 1;
}

/** The coach, about the size it is in the app. It looks towards the pointer, or glances about when there isn't one. */
export default function Bell({ className = "-ml-1.5 w-[72px]" }: { className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const still = useStill();

  useEffect(() => {
    const target = canvas.current;
    if (!target) return;
    const draw = bell(target);
    if (!draw) {
      // No WebGL: the app's own render of it, still.
      target.style.background = "url(/collar/coach.webp) center / 100% 100%";
      return;
    }
    const pose: Pose = { ...REST };
    let frame = 0;
    let before = 0;
    let last = "";
    let pointer: { x: number; y: number; at: number } | null = null;

    const step = (now: number) => {
      const passed = Math.min(0.05, (now - before) / 1000 || 0.016);
      before = now;
      const t = now / 1000;
      let x = 0;
      let y = 0;
      if (!still && pointer && now - pointer.at < 6000) {
        const box = target.getBoundingClientRect();
        x = Math.max(-1, Math.min(1, (pointer.x - box.left - box.width / 2) / 420));
        y = Math.max(-1, Math.min(1, -(pointer.y - box.top - box.height * 0.6) / 420));
      } else if (!still) {
        const c = t % 9;
        x = 0.6 * (ease(c, 1.6, 1.9) - ease(c, 3.2, 3.5) - ease(c, 5.6, 5.9) + ease(c, 7, 7.3));
      }
      // Its eyes get there first and its body follows.
      const quick = 1 - Math.exp(-passed * 14);
      const slow = 1 - Math.exp(-passed * 5);
      pose.x += (x * 4 - pose.x) * quick;
      pose.y += (y * 3 - pose.y) * quick;
      pose.yaw += (x * 0.36 - pose.yaw) * slow;
      pose.pitch += (-y * 0.1 - pose.pitch) * slow;
      pose.open = still ? 1 : blink(t);
      // At rest nothing changes, so nothing is drawn.
      const key = [pose.x, pose.y, pose.yaw * 40, pose.pitch * 40, pose.open * 10, target.clientWidth].map((v) => v.toFixed(2)).join();
      if (key !== last) draw(pose);
      last = key;
      frame = requestAnimationFrame(step);
    };
    const move = (e: PointerEvent) => {
      if (e.pointerType === "mouse") pointer = { x: e.clientX, y: e.clientY, at: performance.now() };
    };
    // From a little before it's on screen, so it's there when you get to it.
    const watch = new IntersectionObserver(
      ([entry]) => {
        cancelAnimationFrame(frame);
        if (entry.isIntersecting) frame = requestAnimationFrame(step);
      },
      { rootMargin: "300px" },
    );
    watch.observe(target);
    window.addEventListener("pointermove", move, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      watch.disconnect();
      window.removeEventListener("pointermove", move);
    };
  }, [still]);

  return (
    <canvas
      ref={canvas}
      role="img"
      aria-label="The coach, a grey kettlebell with two eyes"
      className={`block ${className}`}
      style={{ aspectRatio: `${VIEW.width} / ${VIEW.height}` }}
    />
  );
}
