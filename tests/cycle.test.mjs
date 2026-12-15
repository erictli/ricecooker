// Run with node --experimental-strip-types --test tests/cycle.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { cycle, initial, programs } from "../src/app/cycle.ts";

const press = (state, key, now = 0) => cycle(state, { key, now });
const started = press(initial, "tick");

test("the clock follows elapsed time, including a tab left in the background", () => {
  assert.equal(press(started, "tick", 3300).seconds, 57);
  const warm = press(started, "tick", 67000);
  assert.equal(warm.mode, "warm");
  assert.equal(warm.seconds, 0);
  assert.equal(press(warm, "cook", 69000).seconds, 60);
});

test("lifting the lid freezes the countdown until it closes", () => {
  const open = press(started, "lid", 12000);
  assert.equal(open.seconds, 48);
  assert.equal(press(open, "tick", 180000).seconds, 48);
  const closed = press(open, "lid", 200000);
  assert.equal(press(closed, "tick", 201000).seconds, 47);
});

test("a manually paused or reset cooker stays stopped when the lid closes", () => {
  const paused = press(started, "cook", 10000);
  const open = press(paused, "lid", 15000);
  const closed = press(open, "lid", 20000);
  assert.equal(press(closed, "tick", 50000).seconds, 50);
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
  assert.equal(press(state, "pre").seconds, 55);
  assert.equal(press(state, "timer").seconds, 90);
  for (let i = 0; i < 45; i++) state = press(state, "up");
  assert.equal(state.seconds, 599);
  for (let i = 0; i < 45; i++) state = press(state, "down");
  assert.equal(state.seconds, 1);
});
