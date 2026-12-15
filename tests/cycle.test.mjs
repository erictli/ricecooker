// Run with node --experimental-strip-types --test tests/cycle.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { cycle, initial, programs } from "../src/app/cycle.ts";

const press = (state, key, now = 0) => cycle(state, { key, now });
const started = press(initial, "tick");

test("white rice counts down 30 seconds, plays the tune, then opens once", () => {
  assert.equal(started.seconds, 30);
  assert.equal(press(started, "tick", 3300).seconds, 27);
  assert.equal(press(started, "tick", 29999).seconds, 1);
  const done = press(started, "tick", 30000);
  assert.equal(done.mode, "finishing");
  assert.equal(done.open, false);
  assert.equal(done.seconds, 0);
  assert.deepEqual(press(started, "tick", 67000), done);
  assert.equal(press(done, "tick", 32100), done);
  const warm = press(done, "finished", 33200);
  assert.equal(warm.mode, "warm");
  assert.equal(warm.open, true);
  const closed = press(warm, "lid", 34700);
  assert.equal(closed.open, false);
  assert.equal(press(closed, "finished", 36000), closed);
  assert.equal(press(closed, "cook", 39000).seconds, 30);
});

test("manual input cancels automatic opening, including a release at zero", () => {
  const done = press(started, "tick", 30000);
  for (const key of ["lid", "cook", "reset", "warm", "up", "down", "timer", "pre", "menu"]) {
    const interrupted = press(done, key, 31000);
    assert.equal(interrupted.open, key === "lid");
    assert.equal(press(interrupted, "finished", 33200), interrupted);
  }
  const manual = press(started, "warm", 10000);
  assert.equal(press(manual, "finished", 35000), manual);
  assert.equal(press(started, "lid", 30000).mode, "warm");
});

test("lifting the lid freezes the countdown until it closes", () => {
  const open = press(started, "lid", 12000);
  assert.equal(open.seconds, 18);
  assert.equal(press(open, "tick", 180000).seconds, 18);
  const closed = press(open, "lid", 200000);
  assert.equal(press(closed, "tick", 201000).seconds, 17);
});

test("a manually paused or reset cooker stays stopped when the lid closes", () => {
  const paused = press(started, "cook", 10000);
  const open = press(paused, "lid", 15000);
  const closed = press(open, "lid", 20000);
  assert.equal(press(closed, "tick", 50000).seconds, 20);
  const reset = press(open, "reset");
  assert.equal(reset.open, true);
  assert.equal(press(reset, "lid").mode, "idle");
  assert.equal(press(reset, "cook").open, false);
});

test("programs, presets and adjustments stay inside the three-digit LCD", () => {
  let state = press(initial, "reset");
  for (let i = 1; i <= programs.length; i++) {
    state = press(state, "menu");
    assert.equal(state.menu, i % programs.length);
    assert.equal(state.seconds, programs[state.menu][1]);
  }
  assert.equal(press(state, "pre").seconds, 25);
  assert.equal(press(state, "timer").seconds, 60);
  for (let i = 0; i < 45; i++) state = press(state, "up");
  assert.equal(state.seconds, 599);
  for (let i = 0; i < 45; i++) state = press(state, "down");
  assert.equal(state.seconds, 1);
});
