// Home to home, the relay's part: a box of sealed envelopes for each home.
//
// A Luma drops an envelope for another home; that home fetches what's waiting. The relay can't open an envelope (it's
// sealed to the other home's key, which never leaves that home) and isn't told who sent it: nothing about the sender
// is stored, not the device and not the account. What it holds: the home an envelope is for, the envelope, and when
// it arrived. An envelope is deleted when it's fetched, and after seven days if it never is.
//
// Only the home itself can fetch its box: it signs "luma home take|<home>|<time>" with its own signing key, and a
// home's name IS the fingerprint of that key, so nobody can ask for another home's box.
import crypto from "node:crypto";

export const HOME = /^[a-p]{20}$/;
export const ENVELOPE_LONGEST = 8000;      // characters of base64url; the biggest envelope a Luma makes is about 5,600
export const BOX_HOLDS = 100;
export const KEPT_FOR_MS = 7 * 86400_000;
export const PROOF_GOOD_FOR_MS = 120_000;
const B64URL = /^[A-Za-z0-9_-]+$/;

const letters = (bytes) => Array.from(bytes, (b) => String.fromCharCode(97 + (b >> 4)) + String.fromCharCode(97 + (b & 15))).join("");

// A home's name on the wire, exactly as the device makes it (luma.agent.homes._id).
export function homeId(signPublic) {
  return letters(crypto.createHash("sha256").update(Buffer.concat([Buffer.from("luma home"), signPublic])).digest().subarray(0, 10));
}

// Is this the shape of an envelope for that home? The relay can check the outside and nothing else.
export function looksSealed(envelope, to) {
  if (typeof envelope !== "string" || envelope.length > ENVELOPE_LONGEST || !B64URL.test(envelope)) return false;
  try {
    const outer = JSON.parse(Buffer.from(envelope, "base64url").toString("utf8"));
    const keys = Object.keys(outer).sort().join(",");
    return keys === "box,nonce,once,to,v" && outer.v === 1 && outer.to === to
      && [outer.box, outer.nonce, outer.once].every((part) => typeof part === "string" && B64URL.test(part));
  } catch { return false; }
}

export function proofHolds({ home, key, at, sig }, nowMs) {
  try {
    if (!HOME.test(String(home)) || !Number.isFinite(at) || Math.abs(nowMs - at) > PROOF_GOOD_FOR_MS) return false;
    const raw = Buffer.from(String(key), "base64url");
    if (raw.length !== 32 || homeId(raw) !== home) return false;
    const publicKey = crypto.createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: raw.toString("base64url") }, format: "jwk" });
    return crypto.verify(null, Buffer.from(`luma home take|${home}|${at}`), publicKey, Buffer.from(String(sig), "base64url"));
  } catch { return false; }
}

export function homesRoutes({ db, now, authDevice, allowed, HttpError }) {
  const tidy = () => db.dropHomeEnvelopesBefore(new Date(now() - KEPT_FOR_MS).toISOString()).catch(() => {});
  return {
    // A Luma leaves an envelope for another home. Who left it isn't kept.
    async "homes-drop"({ headers, body }) {
      const { device } = await authDevice(headers);
      if (!allowed("homes-drop:" + device.id, 120, 3600_000, now())) throw new HttpError(429, "slow_down", "That's a lot of notes in an hour. Try again later.");
      const to = String(body.to || "");
      if (!HOME.test(to) || !looksSealed(body.envelope, to)) throw new HttpError(400, "not_sealed", "That isn't a sealed envelope for a home.");
      await tidy();
      if ((await db.countHomeEnvelopes(to)) >= BOX_HOLDS) throw new HttpError(429, "box_full", "That home has a lot waiting. It'll take more once it's been fetched.");
      await db.insertHomeEnvelope({ to_home: to, envelope: body.envelope });
      return { status: 200, json: { ok: true } };
    },

    // A home fetches its own box, and proves it's that home by signing for it. Fetched envelopes are deleted.
    async "homes-take"({ headers, body }) {
      await authDevice(headers);
      const proof = { home: String(body.home || ""), key: body.key, at: Number(body.at), sig: body.sig };
      if (!proofHolds(proof, now())) throw new HttpError(403, "not_this_home", "That box belongs to another home.");
      await tidy();
      const rows = await db.takeHomeEnvelopes(proof.home, 50);
      return { status: 200, json: { envelopes: rows.map((row) => row.envelope) } };
    },
  };
}
