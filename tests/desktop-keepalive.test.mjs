// Luma Desktop keeping Luma up all day and all night (desktop/keepalive.js). Run from the top of the repo:
//   node --test tests/desktop-keepalive.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const k = require("../desktop/keepalive.js");

test("a stop now and then is restarted quickly", () => {
  const out = k.afterStop([], 1_000_000);
  assert.equal(out.resting, false);
  assert.ok(out.wait <= 10000);
});

test("stopping over and over rests, then tries again: it never gives up for good", () => {
  let stops = [];
  let now = 1_000_000;
  let out;
  for (let i = 0; i < k.MAX_QUICK; i++) { out = k.afterStop(stops, now); stops = out.stops; now += 1000; }
  assert.equal(out.resting, true);
  assert.equal(out.wait, k.COOL_OFF);
  assert.deepEqual(out.stops, []);                       // after the rest it starts counting afresh
  const again = k.afterStop(out.stops, now + k.COOL_OFF);
  assert.equal(again.resting, false);
});

test("stops far apart never add up to a rest", () => {
  let stops = [];
  for (let i = 0; i < 50; i++) {
    const out = k.afterStop(stops, i * (k.QUICK + 1));
    assert.equal(out.resting, false);
    stops = out.stops;
  }
});

test("a Luma that's there but doesn't answer is restarted after two minutes of silence", () => {
  const at = { running: true, startedAt: 0, now: 10 * 60 * 1000 };
  let misses = 0;
  let restart = false;
  for (let i = 0; i < k.HUNG_AFTER; i++) ({ misses, restart } = k.afterCheck(misses, false, at));
  assert.equal(restart, true);
  assert.equal(k.HUNG_AFTER * k.CHECK_EVERY, 2 * 60 * 1000);
});

test("one answer clears the count, and a Luma still starting is left alone", () => {
  const at = { running: true, startedAt: 0, now: 10 * 60 * 1000 };
  let { misses } = k.afterCheck(0, false, at);
  ({ misses } = k.afterCheck(misses, false, at));
  ({ misses } = k.afterCheck(misses, true, at));
  assert.equal(misses, 0);
  const starting = { running: true, startedAt: 0, now: 60 * 1000 };
  assert.deepEqual(k.afterCheck(10, false, starting), { misses: 0, restart: false });
  assert.deepEqual(k.afterCheck(10, false, { running: false, startedAt: 0, now: 1e9 }), { misses: 0, restart: false });
});

test("the computer stays awake while Luma works, or all the time on power when asked, never on battery for that", () => {
  assert.equal(k.stayAwake({ busy: true, alwaysOn: false, onBattery: true }), true);
  assert.equal(k.stayAwake({ busy: false, alwaysOn: true, onBattery: false }), true);
  assert.equal(k.stayAwake({ busy: false, alwaysOn: true, onBattery: true }), false);
  assert.equal(k.stayAwake({ busy: false, alwaysOn: false, onBattery: false }), false);
});
