// The memory vault, the relay's part: a box of locked records for each home (luma.memory.vault on the device).
//
// A home that said yes keeps its days here a second time, so they aren't lost with the device. Each record is locked
// on the device with a key that never leaves it. The relay can't open one and is told nothing about it: its name is a
// keyed fingerprint (it can't tell which day a record is), and no device or account is stored beside it. What it
// holds: the box a record is in, its name, the locked bytes, and when it was written.
//
// Only the home itself can reach its box: every call is signed "luma vault|<box>|<time>" with the home's vault key,
// and a box's name IS the fingerprint of that key, so nobody can ask for another home's box. A record is deleted when
// its home deletes it (forgetting at home, or taking the yes back), never by anyone else.
import crypto from "node:crypto";

export const BOX = /^[a-p]{20}$/;
export const NAME = /^[0-9a-f]{32}$/;
export const RECORD_LONGEST = 400_000;     // characters of base64url; a day's part is a few thousand
export const BOX_HOLDS = 60_000;           // records: a hundred years of days, their parts and their months
export const PROOF_GOOD_FOR_MS = 120_000;
const B64URL = /^[A-Za-z0-9_-]+$/;

const letters = (bytes) => Array.from(bytes, (b) => String.fromCharCode(97 + (b >> 4)) + String.fromCharCode(97 + (b & 15))).join("");

// A box's name, exactly as the device makes it (luma.memory.vault.box).
export function boxId(signPublic) {
  return letters(crypto.createHash("sha256").update(Buffer.concat([Buffer.from("luma vault"), signPublic])).digest().subarray(0, 10));
}

export function proofHolds({ box, key, at, sig }, nowMs) {
  try {
    if (!BOX.test(String(box)) || !Number.isFinite(at) || Math.abs(nowMs - at) > PROOF_GOOD_FOR_MS) return false;
    const raw = Buffer.from(String(key), "base64url");
    if (raw.length !== 32 || boxId(raw) !== box) return false;
    const publicKey = crypto.createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: raw.toString("base64url") }, format: "jwk" });
    return crypto.verify(null, Buffer.from(`luma vault|${box}|${at}`), publicKey, Buffer.from(String(sig), "base64url"));
  } catch { return false; }
}

// Is this the shape of a locked record? The relay can check the outside and nothing else.
export function looksLocked(name, blob) {
  return typeof name === "string" && NAME.test(name) && typeof blob === "string" && blob.length >= 40 && blob.length <= RECORD_LONGEST && B64URL.test(blob);
}

export function vaultRoutes({ db, now, authDevice, allowed, HttpError }) {
  const mine = async (headers, body) => {
    const { device } = await authDevice(headers);
    const proof = { box: String(body.box || ""), key: body.key, at: Number(body.at), sig: body.sig };
    if (!proofHolds(proof, now())) throw new HttpError(403, "not_this_home", "That box belongs to another home.");
    return { device, box: proof.box };
  };
  return {
    // The names of what a home's box holds. Names only: enough for the home to see what to add and what to delete.
    async "vault-names"({ headers, body }) {
      const { box } = await mine(headers, body);
      return { status: 200, json: { names: await db.listVaultNames(box) } };
    },

    // A home puts a locked record in its box, or puts a newer one in its place.
    async "vault-put"({ headers, body }) {
      const { device, box } = await mine(headers, body);
      if (!allowed("vault-put:" + device.id, 3000, 3600_000, now())) throw new HttpError(429, "slow_down", "That's a lot to save in an hour. The rest goes next time.");
      if (!looksLocked(body.name, body.blob)) throw new HttpError(400, "not_locked", "That isn't a locked record.");
      if (!(await db.hasVaultRecord(box, body.name)) && (await db.countVaultRecords(box)) >= BOX_HOLDS) throw new HttpError(413, "box_full", "That box is full.");
      await db.putVaultRecord({ box, name: body.name, blob: body.blob, bytes: body.blob.length });
      return { status: 200, json: { ok: true } };
    },

    // A home fetches one of its own records (a new device, restored from the owner's backup, getting its days back).
    async "vault-get"({ headers, body }) {
      const { box } = await mine(headers, body);
      if (!NAME.test(String(body.name || ""))) throw new HttpError(400, "not_locked", "That isn't a record's name.");
      const row = await db.getVaultRecord(box, body.name);
      if (!row) throw new HttpError(404, "not_there", "That record isn't in the box.");
      return { status: 200, json: { blob: row.blob } };
    },

    // A home deletes records from its own box: what was forgotten at home, or everything when the yes is taken back.
    async "vault-delete"({ headers, body }) {
      const { box } = await mine(headers, body);
      const names = Array.isArray(body.names) ? body.names.filter((name) => NAME.test(String(name))).slice(0, 500) : [];
      if (names.length) await db.deleteVaultRecords(box, names);
      return { status: 200, json: { deleted: names.length } };
    },
  };
}
