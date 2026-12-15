// Short demonstration cycles in seconds, in the order shown by the Menu key.
export const programs = [
  ["White rice", 30],
  ["Regular or sushi", 55],
  ["Softer", 75],
  ["Harder", 50],
  ["Quick", 20],
  ["Mixed", 80],
  ["Porridge", 105],
  ["Sweet", 70],
  ["Semi-brown", 90],
  ["Brown", 120],
] as const;

export type Key = "lid" | "cook" | "warm" | "reset" | "timer" | "down" | "up" | "pre" | "menu";
type Cycle = {
  open: boolean;
  mode: "cooking" | "paused" | "finishing" | "warm" | "idle";
  seconds: number;
  end: number | null;
  menu: number;
  pre: boolean;
};

export const initial: Cycle = {
  open: false,
  mode: "cooking",
  seconds: programs[0][1],
  end: null,
  menu: 0,
  pre: false,
};

function run(c: Cycle, now: number, seconds: number): Cycle {
  return { ...c, mode: "cooking", seconds, end: now + seconds * 1000 };
}

function tick(c: Cycle, now: number): Cycle {
  if (c.open || c.mode !== "cooking") return c;
  if (c.end === null) return run(c, now, c.seconds);
  const seconds = Math.max(0, Math.ceil((c.end - now) / 1000));
  if (!seconds) return { ...c, seconds, end: null, mode: "finishing" };
  return seconds === c.seconds ? c : { ...c, seconds };
}

export function cycle(prev: Cycle, { key, now }: { key: Key | "tick" | "finished"; now: number }): Cycle {
  // A manual action during the tune takes priority over the automatic release.
  if (key === "finished") return prev.mode === "finishing" ? { ...prev, mode: "warm", open: true } : prev;
  // Use a deadline so a backgrounded tab catches up on the first tick back.
  const c = tick(prev, now);
  const duration = (menu: number, pre: boolean) => programs[menu][1] - (pre ? 5 : 0);
  const setTime = (seconds: number) =>
    c.mode === "cooking" && !c.open ? run(c, now, seconds) : { ...c, seconds, end: null, mode: "paused" as const };
  switch (key) {
    case "tick":
      return c;
    case "lid":
      if (c.mode === "finishing") return { ...c, open: true, mode: "warm" };
      // Freeze the remaining time while open, resuming only an active cycle.
      if (c.open && c.mode === "cooking") return run({ ...c, open: false }, now, c.seconds);
      return { ...c, open: !c.open, end: null };
    case "cook":
      if (!c.open && c.mode === "cooking") return { ...c, mode: "paused", end: null };
      return run({ ...c, open: false }, now, c.seconds || duration(c.menu, c.pre));
    case "reset":
      return { ...initial, mode: "idle", seconds: 0, open: c.open };
    case "warm":
      return { ...c, mode: c.mode === "warm" || c.mode === "finishing" ? "idle" : "warm", seconds: 0, end: null };
    case "timer":
      return setTime(c.seconds >= 180 ? 30 : (Math.floor(c.seconds / 30) + 1) * 30);
    case "up":
    case "down":
      return setTime(Math.max(1, Math.min(599, c.seconds + (key === "up" ? 15 : -15))));
    case "pre":
      return { ...setTime(duration(c.menu, !c.pre)), pre: !c.pre };
    case "menu": {
      const menu = (c.menu + 1) % programs.length;
      return { ...setTime(duration(menu, c.pre)), menu };
    }
  }
}
