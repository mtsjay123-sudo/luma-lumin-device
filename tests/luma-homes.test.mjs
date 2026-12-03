// Home to home, the relay's part (api/_lib/luma-homes.js): a box of sealed envelopes for each home.
import test from "node:test";
import assert from "node:assert/strict";
import { createService } from "../api/_lib/luma-cloud.js";
import { memoryDb } from "../api/_lib/luma-memory-db.js";
import { homeId, proofHolds, looksSealed, BOX_HOLDS, KEPT_FOR_MS } from "../api/_lib/luma-homes.js";

// Made by a device (luma.agent.homes.take_proof) from a key that belongs to nobody: the relay reads what a Luma writes.
const PROOF = { home: "dnnbhcggdlgljecbkagn", key: "OApVwfSWnVpisfx4bY0yRN-whU1FccrNU2hUk4_hKa0", at: 1795435200000,
  sig: "dQOkbu_8cE8zU7lAsjkgJoBZuAcgX_8leKmXk-DWK4QuD6N9y7mjQ78SI7kSIZyZO7YpvbICQl5gtV0f6OV7Dw" };
const OTHER = "abcdefghijklmnopabcd";
const sealed = (to, box = "AAAA") => Buffer.from(JSON.stringify({ v: 1, to, once: "AAAA", nonce: "AAAA", box })).toString("base64url");

async function setup() {
  let clock = PROOF.at;
  const db = memoryDb(() => clock);      // rows are stamped by the same clock the relay tidies by
  const service = createService({ env: {}, db, fetch: async () => { throw new Error("the relay calls nobody for this"); }, now: () => clock });
  const call = (route, args = {}) => service.routes[route]({ headers: {}, body: {}, form: {}, raw: "", query: {}, ip: "10.1.1.1", ...args });
  const made = await call("account-create", { body: { email: `home${Math.random()}@example.com`, key: "ab".repeat(32), name: "Maya", device_name: "Kitchen Luma" } });
  const headers = { authorization: `Bearer ${made.json.device_token}` };
  return { db, call, headers, tick: (ms) => (clock += ms) };
}
const refused = async (promise, status, code) => {
  await assert.rejects(promise, (error) => error.status === status && error.code === code);
};

test("the relay reads a home's name and its proof the way a device writes them", () => {
  assert.equal(homeId(Buffer.from(PROOF.key, "base64url")), PROOF.home);
  assert.equal(proofHolds(PROOF, PROOF.at), true);
  assert.equal(proofHolds(PROOF, PROOF.at + 121_000), false);                       // a proof is good for two minutes
  assert.equal(proofHolds({ ...PROOF, at: PROOF.at + 1 }, PROOF.at), false);        // the time is part of what's signed
  assert.equal(proofHolds({ ...PROOF, home: OTHER }, PROOF.at), false);             // a home's name is its key's fingerprint
  assert.equal(proofHolds({ ...PROOF, sig: PROOF.sig.replace(/^./, "e") }, PROOF.at), false);
  assert.equal(proofHolds({}, PROOF.at), false);
});

test("an envelope is checked from the outside only", () => {
  assert.equal(looksSealed(sealed(OTHER), OTHER), true);
  assert.equal(looksSealed(sealed(OTHER), PROOF.home), false);                      // written to another home
  assert.equal(looksSealed(Buffer.from(JSON.stringify({ v: 1, to: OTHER, once: "AAAA", nonce: "AAAA", box: "AAAA", from: "me" })).toString("base64url"), OTHER), false);
  assert.equal(looksSealed("hello mom", OTHER), false);
  assert.equal(looksSealed(sealed(OTHER, "A".repeat(9000)), OTHER), false);
});

test("a Luma drops an envelope, and only the home it's for can fetch it", async () => {
  const { db, call, headers } = await setup();
  await call("homes-drop", { headers, body: { to: PROOF.home, envelope: sealed(PROOF.home) } });
  assert.deepEqual(Object.keys(db.t.homeEnvelopes[0]).sort(), ["created_at", "envelope", "id", "to_home"]);   // nothing about who left it
  await refused(call("homes-take", { headers, body: { ...PROOF, home: OTHER } }), 403, "not_this_home");
  await refused(call("homes-take", { headers, body: { ...PROOF, sig: "AAAA" } }), 403, "not_this_home");
  await refused(call("homes-take", { body: PROOF }), 401, "auth");
  assert.equal(db.t.homeEnvelopes.length, 1);
  const got = await call("homes-take", { headers, body: PROOF });
  assert.deepEqual(got.json.envelopes, [sealed(PROOF.home)]);
  assert.equal(db.t.homeEnvelopes.length, 0);                                       // fetched is deleted
  assert.deepEqual((await call("homes-take", { headers, body: PROOF })).json.envelopes, []);
});

test("what isn't a sealed envelope for a home is turned away", async () => {
  const { db, call, headers } = await setup();
  await refused(call("homes-drop", { headers, body: { to: PROOF.home, envelope: "goodnight, love you" } }), 400, "not_sealed");
  await refused(call("homes-drop", { headers, body: { to: PROOF.home, envelope: sealed(OTHER) } }), 400, "not_sealed");
  await refused(call("homes-drop", { headers, body: { to: "mom", envelope: sealed("mom") } }), 400, "not_sealed");
  await refused(call("homes-drop", { body: { to: PROOF.home, envelope: sealed(PROOF.home) } }), 401, "auth");
  assert.equal(db.t.homeEnvelopes.length, 0);
});

test("a box holds a hundred, and an envelope nobody fetches is gone in a week", async () => {
  const { db, call, headers, tick } = await setup();
  for (let i = 0; i < BOX_HOLDS; i += 1) await db.insertHomeEnvelope({ to_home: PROOF.home, envelope: sealed(PROOF.home) });
  await refused(call("homes-drop", { headers, body: { to: PROOF.home, envelope: sealed(PROOF.home) } }), 429, "box_full");
  await call("homes-drop", { headers, body: { to: OTHER, envelope: sealed(OTHER) } });          // another home's box isn't full
  tick(KEPT_FOR_MS + 60_000);
  await call("homes-drop", { headers, body: { to: OTHER, envelope: sealed(OTHER) } });
  assert.equal(db.t.homeEnvelopes.length, 1);
});
