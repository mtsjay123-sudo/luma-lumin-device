// The memory vault, the relay's part (api/_lib/luma-vault.js): a box of locked records for each home that said yes.
import test from "node:test";
import assert from "node:assert/strict";
import { createService } from "../api/_lib/luma-cloud.js";
import { memoryDb } from "../api/_lib/luma-memory-db.js";
import { boxId, proofHolds, looksLocked, BOX_HOLDS } from "../api/_lib/luma-vault.js";

// Made by a device (luma.memory.vault.proof) from a key that belongs to nobody: the relay reads what a Luma writes.
const PROOF = { box: "jgahilfdjecmfmadnfdn", key: "sqXZ92eXhsKGq3FP48a22pZaq0tvnYJCPT9Weptm2kk", at: 1795435200000,
  sig: "AvdP6-mvObG-wCucDyqwsoizASoWhqD2mJzH3n_-B3O1migUIwhzdJdhUyzWVIlGMStOrQ0WGTFH_Gn4CMJaDQ" };
const NAME = "6127ba81b8a7647490cae4e0842fb5b6";
const OTHER_NAME = "00112233445566778899aabbccddeeff";
const OTHER_BOX = "abcdefghijklmnopabcd";
const locked = (fill = "A") => fill.repeat(2731);

async function setup() {
  let clock = PROOF.at;
  const db = memoryDb(() => clock);
  const service = createService({ env: {}, db, fetch: async () => { throw new Error("the relay calls nobody for this"); }, now: () => clock });
  const call = (route, args = {}) => service.routes[route]({ headers: {}, body: {}, form: {}, raw: "", query: {}, ip: "10.1.1.1", ...args });
  const made = await call("account-create", { body: { email: `vault${Math.random()}@example.com`, key: "ab".repeat(32), name: "Maya", device_name: "Kitchen Luma" } });
  const headers = { authorization: `Bearer ${made.json.device_token}` };
  return { db, call, headers, tick: (ms) => (clock += ms) };
}
const refused = async (promise, status, code) => {
  await assert.rejects(promise, (error) => error.status === status && error.code === code);
};

test("the relay reads a box's name and its proof the way a device writes them", () => {
  assert.equal(boxId(Buffer.from(PROOF.key, "base64url")), PROOF.box);
  assert.equal(proofHolds(PROOF, PROOF.at), true);
  assert.equal(proofHolds(PROOF, PROOF.at + 121_000), false);                       // a proof is good for two minutes
  assert.equal(proofHolds({ ...PROOF, at: PROOF.at + 1 }, PROOF.at), false);        // the time is part of what's signed
  assert.equal(proofHolds({ ...PROOF, box: OTHER_BOX }, PROOF.at), false);          // a box's name is its key's fingerprint
  assert.equal(proofHolds({ ...PROOF, sig: PROOF.sig.replace(/^./, "e") }, PROOF.at), false);
  assert.equal(proofHolds({}, PROOF.at), false);
});

test("a record is checked from the outside only", () => {
  assert.equal(looksLocked(NAME, locked()), true);
  assert.equal(looksLocked("2026-12-04", locked()), false);                         // a name that says a day is never taken
  assert.equal(looksLocked(NAME, "the spare key is under the flowerpot"), false);   // words aren't a locked record
  assert.equal(looksLocked(NAME, "A".repeat(400_001)), false);
});

test("a home puts, lists, fetches and deletes its own records, and nobody else's", async () => {
  const { db, call, headers } = await setup();
  await call("vault-put", { headers, body: { ...PROOF, name: NAME, blob: locked() } });
  await call("vault-put", { headers, body: { ...PROOF, name: OTHER_NAME, blob: locked("B") } });
  assert.deepEqual((await call("vault-names", { headers, body: PROOF })).json.names, [OTHER_NAME, NAME].sort());
  assert.equal((await call("vault-get", { headers, body: { ...PROOF, name: NAME } })).json.blob, locked());
  await call("vault-put", { headers, body: { ...PROOF, name: NAME, blob: locked("C") } });      // a newer one takes its place
  assert.equal((await call("vault-get", { headers, body: { ...PROOF, name: NAME } })).json.blob, locked("C"));
  assert.equal(db.t.vault.size, 2);
  // What's kept beside a record: its box, its name, its size and when. Nothing about a device or an account.
  assert.deepEqual(Object.keys([...db.t.vault.values()][0]).sort(), ["blob", "box", "bytes", "name", "updated_at"]);
  await refused(call("vault-names", { headers, body: { ...PROOF, box: OTHER_BOX } }), 403, "not_this_home");
  await refused(call("vault-get", { headers, body: { ...PROOF, sig: "AAAA", name: NAME } }), 403, "not_this_home");
  await refused(call("vault-names", { body: PROOF }), 401, "auth");
  await refused(call("vault-put", { headers, body: { ...PROOF, name: "tl:2026-12-04:0", blob: locked() } }), 400, "not_locked");
  await refused(call("vault-get", { headers, body: { ...PROOF, name: "f".repeat(32) } }), 404, "not_there");
  assert.equal((await call("vault-delete", { headers, body: { ...PROOF, names: [NAME, "not a name"] } })).json.deleted, 1);
  assert.deepEqual((await call("vault-names", { headers, body: PROOF })).json.names, [OTHER_NAME]);
});

test("an old proof opens nothing, and a full box takes no more", async () => {
  const { db, call, headers, tick } = await setup();
  for (let i = 0; i < BOX_HOLDS; i += 1) db.t.vault.set(`${PROOF.box}/${String(i).padStart(32, "0")}`, { box: PROOF.box });
  await refused(call("vault-put", { headers, body: { ...PROOF, name: NAME, blob: locked() } }), 413, "box_full");
  tick(121_000);
  await refused(call("vault-names", { headers, body: PROOF }), 403, "not_this_home");
});
