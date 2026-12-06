// The relay's real code, run for a Python test (tests/test_homes_relay.py): one line of JSON in, one line out.
// {"route", "headers", "body"} calls a route; {"tick": ms} moves the relay's clock; {"rows": true} shows the envelopes it
// holds, {"vault": true} the vault's records (tests/test_vault_relay.py).
import readline from "node:readline";
import { createService } from "../../api/_lib/luma-cloud.js";
import { memoryDb } from "../../api/_lib/luma-memory-db.js";

let clock = Number(process.argv[2]) || Date.now();
const db = memoryDb(() => clock);
const service = createService({ env: {}, db, fetch: async () => { throw new Error("the relay calls nobody for this"); }, now: () => clock });
const lines = readline.createInterface({ input: process.stdin });
for await (const line of lines) {
  let out;
  try {
    const ask = JSON.parse(line);
    if (ask.tick) { clock += ask.tick; out = { status: 200, body: { clock } }; }
    else if (ask.rows) out = { status: 200, body: { rows: db.t.homeEnvelopes } };
    else if (ask.vault) out = { status: 200, body: { rows: [...db.t.vault.values()], devices: db.t.devices.length } };
    else {
      const headers = Object.fromEntries(Object.entries(ask.headers || {}).map(([k, v]) => [k.toLowerCase(), v]));
      const got = await service.routes[ask.route]({ headers, body: ask.body || {}, form: {}, raw: "", query: {}, ip: "10.1.1.1" });
      out = { status: got.status, body: got.json };
    }
  } catch (error) {
    out = { status: error.status || 500, body: { error: error.code || "error", message: error.message } };
  }
  process.stdout.write(JSON.stringify(out) + "\n");
}
