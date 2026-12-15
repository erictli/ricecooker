import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { enableSound, finishSeconds, samplesFor } from "../src/app/lidSound.ts";

const camera = JSON.parse(readFileSync(new URL("../src/app/cooker-points.json", import.meta.url)));

// Compare the convex hulls of the sampled glass and key faces in the
// camera view. Their axis-aligned bounding boxes can overlap on a curve.
function separated(a, b) {
  for (const grid of [a, b]) {
    for (const [p, q] of [
      [0, 4],
      [4, 14],
      [14, 10],
      [10, 0],
    ]) {
      const dx = grid[p][0] - grid[q][0],
        dy = grid[p][1] - grid[q][1];
      const project = ([x, y]) => (x * dy - y * dx) / Math.hypot(dx, dy);
      const u = a.map(project),
        v = b.map(project);
      if (Math.max(...u) < Math.min(...v) || Math.max(...v) < Math.min(...u)) return true;
    }
  }
  return false;
}

test("the release, LCD and all eight controls are distinct on the curved fascia", () => {
  const keys = ["catch", "screen", "warm", "cook", "reset", "timer", "down", "up", "pre", "menu"];
  for (const [i, name] of keys.entries()) {
    const grid = camera[name];
    assert.equal(grid.length, 15);
    assert.ok(grid.flat().every((n) => n > 0 && n < 1000));
    for (const other of keys.slice(i + 1)) {
      assert.ok(separated(grid, camera[other]), name + " overlaps " + other);
    }
  }
});

test("only a hot release adds the sound of escaping steam", () => {
  for (const cue of ["release", "stop", "close"]) {
    const hot = samplesFor(cue, 48000, true);
    const cold = samplesFor(cue, 48000, false);
    if (cue === "release") {
      // The initial contact is identical, with a soft hiss just afterwards.
      assert.deepEqual(hot.slice(0, 960), cold.slice(0, 960));
      assert.ok(hot.some((s, i) => Math.abs(s - cold[i]) > 0.001));
    } else {
      assert.deepEqual(hot, cold);
    }
  }
});

test("latch, hinge and button sounds are quiet and settle to silence", () => {
  for (const rate of [44100, 48000]) {
    for (const cue of ["release", "stop", "close", "cook", "pause", "finish"]) {
      const samples = samplesFor(cue, rate, true);
      assert.ok(samples.every((s) => Number.isFinite(s) && Math.abs(s) < 0.07));
      assert.ok(samples.some((s) => Math.abs(s) > 0.01));
      assert.equal(Math.abs(samples[0]), 0);
      assert.ok(Math.abs(samples.at(-1)) < 0.001);
    }
  }
});

test("the finish melody has sixteen distinct notes and a quiet tail before release", () => {
  for (const rate of [44100, 48000]) {
    const tune = samplesFor("finish", rate);
    assert.equal(tune.length, Math.ceil(rate * finishSeconds));
    const notes = tune.reduce((count, v, i) => count + Number(v !== 0 && tune[i - 1] === 0), 0);
    assert.equal(notes, 16);
    assert.ok(tune.slice(-0.02 * rate).every((s) => s === 0));
  }
});

test("a new Cook press restores audio after a browser interruption or closure", () => {
  const original = globalThis.AudioContext;
  try {
    globalThis.AudioContext = class {
      state = "suspended";
      async resume() {
        this.state = "running";
      }
    };
    const first = enableSound(null);
    assert.equal(first.state, "running");
    first.state = "interrupted";
    assert.equal(enableSound(first), first);
    assert.equal(first.state, "running");
    first.state = "closed";
    const next = enableSound(first);
    assert.notEqual(next, first);
    assert.equal(next.state, "running");
  } finally {
    if (original) globalThis.AudioContext = original;
    else delete globalThis.AudioContext;
  }
});

test("starting a cycle gives a higher beep than stopping it", () => {
  const rate = 48000;
  const pitch = (samples) => {
    const crossings = samples.filter((s, i) => s > 0 && samples[i - 1] <= 0);
    return (crossings.length * rate) / samples.length;
  };
  assert.ok(pitch(samplesFor("cook", rate)) > pitch(samplesFor("pause", rate)));
});
