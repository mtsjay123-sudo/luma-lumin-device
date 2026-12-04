// In-memory stand-in for the Supabase tables, for tests and the local dev relay.
import crypto from "node:crypto";

export function memoryDb(clock = null) {
  const t = { accounts: [], devices: [], messages: [], usage: new Map(), optouts: [], events: new Set(), pairings: [], links: [], appMessages: [], homeEnvelopes: [], vault: new Map() };
  const id = () => crypto.randomUUID();
  // Strictly increasing timestamps, so "replies after <cursor>" behaves like Postgres.
  let last = 0;
  const at = () => {
    last = Math.max(last + 1, clock ? clock() : Date.UTC(2026, 9, 3, 12));
    return new Date(last).toISOString();
  };
  return {
    t,
    // The memory vault: locked records in a home's box. Nothing about a device or an account beside one.
    listVaultNames: async (box) => [...t.vault.keys()].filter((k) => k.startsWith(box + "/")).map((k) => k.slice(box.length + 1)).sort(),
    countVaultRecords: async (box) => [...t.vault.keys()].filter((k) => k.startsWith(box + "/")).length,
    hasVaultRecord: async (box, name) => t.vault.has(box + "/" + name),
    putVaultRecord: async (row) => { t.vault.set(row.box + "/" + row.name, { ...row, updated_at: at() }); },
    getVaultRecord: async (box, name) => t.vault.get(box + "/" + name) || null,
    deleteVaultRecords: async (box, names) => { for (const name of names) t.vault.delete(box + "/" + name); },
    // Home to home: sealed envelopes waiting for a home. Nothing about who left one.
    insertHomeEnvelope: async (row) => { const e = { id: id(), created_at: at(), ...row }; t.homeEnvelopes.push(e); return e; },
    countHomeEnvelopes: async (home) => t.homeEnvelopes.filter((e) => e.to_home === home).length,
    takeHomeEnvelopes: async (home, limit) => {
      const mine = t.homeEnvelopes.filter((e) => e.to_home === home).slice(0, limit);
      t.homeEnvelopes = t.homeEnvelopes.filter((e) => !mine.includes(e));
      return mine;
    },
    dropHomeEnvelopesBefore: async (iso) => { t.homeEnvelopes = t.homeEnvelopes.filter((e) => e.created_at >= iso); },
    getDevice: async (x) => t.devices.find((d) => d.id === x) || null,
    touchDevice: async (x, when) => { const d = t.devices.find((r) => r.id === x); if (d) d.last_seen_at = when; },
    insertDevice: async (row) => { const d = { id: id(), revoked_at: null, ...row }; t.devices.push(d); return d; },
    getAccount: async (x) => t.accounts.find((a) => a.id === x) || null,
    getAccountByPhone: async (p) => t.accounts.find((a) => a.owner_phone === p) || null,
    getAccountByEmail: async (e) => t.accounts.find((a) => a.email === e) || null,
    getAccountByCustomer: async (c) => t.accounts.find((a) => a.stripe_customer_id === c) || null,
    getAccountByNumber: async (n) => t.accounts.find((a) => a.assigned_number === n) || null,
    insertAccount: async (row) => { const a = { id: id(), plan: "free", subscription_status: null, assigned_number: null, ...row }; t.accounts.push(a); return a; },
    updateAccount: async (x, patch) => { const a = t.accounts.find((r) => r.id === x); Object.assign(a, patch); return a; },
    usage: async (a, p) => t.usage.get(a + p) || 0,
    brainGate: async (deviceId, p, seen) => {
      const device = t.devices.find((d) => d.id === deviceId) || null;
      if (device) device.last_seen_at = seen;
      const account = device ? t.accounts.find((a) => a.id === device.account_id) || null : null;
      return { device, account, usage: account ? t.brain?.get(account.id + p) || null : null };
    },
    brainUsage: async (a, p) => ({ micros: 0, calls: 0, tokens_in: 0, tokens_out: 0, cache_read: 0, ms: 0, ...(t.brain?.get(a + p) || {}) }),
    addBrainUsage: async (a, p, row) => {
      t.brain = t.brain || new Map();
      const have = t.brain.get(a + p) || {};
      t.brain.set(a + p, Object.fromEntries(["micros", "calls", "tokens_in", "tokens_out", "cache_read", "ms"].map((k) => [k, (have[k] || 0) + (row[k] || 0)])));
    },
    reserveText: async (a, p, limit) => { const n = t.usage.get(a + p) || 0; if (n >= limit) return null; t.usage.set(a + p, n + 1); return n + 1; },
    releaseText: async (a, p) => { const n = t.usage.get(a + p) || 0; if (n > 0) t.usage.set(a + p, n - 1); },
    findMessageByRef: async (d, r) => t.messages.find((m) => m.device_id === d && m.client_ref === r) || null,
    insertMessage: async (row) => {
      if (row.client_ref && t.messages.some((m) => m.device_id === row.device_id && m.client_ref === row.client_ref)) throw Object.assign(new Error("dup"), { status: 409 });
      const m = { id: id(), created_at: at(), kind: "reply", ...row }; t.messages.push(m); return m;
    },
    updateMessage: async (x, patch) => Object.assign(t.messages.find((m) => m.id === x), patch),
    updateMessageBySid: async (sid, patch) => { const m = t.messages.find((r) => r.provider_sid === sid); return m ? Object.assign(m, patch) : null; },
    recentOutbound: async (a) => t.messages.filter((m) => m.account_id === a && m.direction === "out").length,
    hasTexted: async (a, n) => t.messages.some((m) => m.account_id === a && m.direction === "out" && m.kind === "reply" && m.to_number === n && m.status !== "failed"),
    isOptedOut: async (n, a) => t.optouts.some((o) => o.number === n && (o.account_id === null || o.account_id === a)),
    addOptOut: async (n, a) => { if (!t.optouts.some((o) => o.number === n && o.account_id === a)) t.optouts.push({ number: n, account_id: a }); },
    removeOptOut: async (n, a) => { t.optouts = t.optouts.filter((o) => !(o.number === n && o.account_id === a)); },
    inbox: async (a, after) => t.messages.filter((m) => m.account_id === a && m.direction === "in" && m.created_at > after),
    lastSenderTo: async (n, via) => { const m = [...t.messages].reverse().find((r) => r.direction === "out" && r.kind === "reply" && r.to_number === n && (r.from_number === via || r.from_number === null)); return m ? { id: m.account_id } : null; },
    recordEvent: async (e) => (t.events.has(e) ? false : (t.events.add(e), true)),
    updateDevice: async (x, patch) => Object.assign(t.devices.find((d) => d.id === x), patch),
    insertPairing: async (row) => { const p = { id: id(), used_at: null, created_at: at(), ...row }; t.pairings.push(p); return p; },
    getPairing: async (x) => t.pairings.find((p) => p.id === x) || null,
    usePairing: async (x, when) => { const p = t.pairings.find((r) => r.id === x && !r.used_at); if (!p) return null; p.used_at = when; return p; },
    openPairings: async (d, nowIso) => t.pairings.filter((p) => p.device_id === d && !p.used_at && p.expires_at > nowIso).length,
    insertAppLink: async (row) => { const l = { id: id(), created_at: at(), last_seen_at: null, revoked_at: null, push_subscription: null, ...row }; t.links.push(l); return l; },
    getAppLink: async (x) => t.links.find((l) => l.id === x) || null,
    updateAppLink: async (x, patch) => Object.assign(t.links.find((l) => l.id === x), patch),
    touchAppLink: async (x, when) => { const l = t.links.find((r) => r.id === x); if (l) l.last_seen_at = when; },
    listAppLinks: async (d) => t.links.filter((l) => l.device_id === d && !l.revoked_at),
    insertAppMessage: async (row) => {
      const dup = t.appMessages.find((m) => m.link_id === row.link_id && m.client_ref === row.client_ref);
      if (dup) return dup;
      const m = { id: id(), created_at: at(), ...row }; t.appMessages.push(m); return m;
    },
    findAppMessage: async (l, ref) => t.appMessages.find((m) => m.link_id === l && m.client_ref === ref) || null,
    recentAppMessages: async (l, dir, since) => t.appMessages.filter((m) => m.link_id === l && m.direction === dir && m.created_at >= since).length,
    appMessagesAtLeast: async (l, dir, since, n) => t.appMessages.filter((m) => m.link_id === l && m.direction === dir && m.created_at >= since).length >= n,
    appMessagesForLink: async (l, after, before) => t.appMessages.filter((m) => m.link_id === l && m.direction === "down" && m.created_at > after && m.created_at <= before).slice(0, 50),
    appMessagesForDevice: async (d, after, before) => t.appMessages.filter((m) => m.device_id === d && m.direction === "up" && m.created_at > after && m.created_at <= before).slice(0, 50),
    pruneAppMessages: async (d, before) => { t.appMessages = t.appMessages.filter((m) => !(m.device_id === d && m.created_at < before)); },
  };
}

