// Keeping Luma's runtime up all day and all night on a computer (the owner, Dec 6: "it should work 24/7").
// Only the decisions live here, so they can be tested without Electron (tests/desktop-keepalive.test.mjs);
// main.js does what they say.
"use strict";

const QUICK = 2 * 60 * 1000;      // stops this close together count as "stopping over and over"
const MAX_QUICK = 5;              // that many, and Luma rests instead of spinning
const COOL_OFF = 5 * 60 * 1000;   // ...for this long, then tries again, as often as it takes
const CHECK_EVERY = 30 * 1000;    // how often a running Luma is asked if it's there
const HUNG_AFTER = 4;             // unanswered that many times in a row (two minutes): it's stuck, so it's restarted
const STARTING = 3 * 60 * 1000;   // a Luma still starting (loading its brain) isn't asked

// Luma stopped by itself. Until Dec 6 five stops in two minutes made the app give up until someone opened it again,
// so a Mac left on overnight could lose Luma for good. Now it rests and tries again, and keeps trying.
function afterStop(stops, now) {
  const recent = stops.filter((t) => now - t < QUICK).concat(now);
  if (recent.length >= MAX_QUICK) return { stops: [], wait: COOL_OFF, resting: true };
  return { stops: recent, wait: Math.min(10000, 800 * recent.length), resting: false };
}

// A Luma whose process is still there but doesn't answer is stuck (a hung brain call, a deadlock): nothing restarted
// it before. Asked every CHECK_EVERY; HUNG_AFTER misses in a row and it's stopped, so afterStop brings it back.
function afterCheck(misses, answered, { running, startedAt, now }) {
  if (!running || now - startedAt < STARTING) return { misses: 0, restart: false };
  const next = answered ? 0 : misses + 1;
  return { misses: next, restart: next >= HUNG_AFTER };
}

// Whether to keep this computer from going to sleep. Working on something always does, as before. "Keep Luma on all
// the time" does too, but not on battery: a laptop left unplugged would run flat and then nothing works.
function stayAwake({ busy, alwaysOn, onBattery }) {
  return Boolean(busy || (alwaysOn && !onBattery));
}

module.exports = { QUICK, MAX_QUICK, COOL_OFF, CHECK_EVERY, HUNG_AFTER, STARTING, afterStop, afterCheck, stayAwake };
