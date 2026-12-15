// A stand-in Mac for luma.control.computer.DO_SCRIPT: the script itself is run, unchanged, against a window made of plain
// objects that answer the way System Events' do (role(), name(), enabled(), focused(), actions.AXPress.perform(), and
// System Events' keystroke and keyCode). What comes back is what the script returned and everything it did.
// node atonce_mac.cjs <file holding {script, job, mac}>
const fs = require("fs");
const { script, job, mac } = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const did = [];
function element(spec, app) {
  const el = {
    role: () => spec.role, subrole: () => (spec.secure ? "AXSecureTextField" : ""),
    name: () => spec.name || "", description: () => spec.description || "", title: () => "",
    enabled: () => spec.enabled !== false, value: () => spec.value || "",
    actions: { AXPress: { perform: () => { if (spec.stuck) throw new Error("no"); did.push({ press: spec.name || spec.description, app: app.name }); } } },
  };
  Object.defineProperty(el, "focused", { get: () => () => spec.focused === true && spec.focusable !== false,
    set: (v) => { if (spec.focusable !== false) { for (const o of app.elements) o.focused = false; spec.focused = !!v; } } });
  return el;
}
function proc(app) {
  const p = { name: () => app.name, windows: () => (app.elements ? [{ name: () => app.window || "", entireContents: () => app.elements.map((e) => element(e, app)) }] : []) };
  Object.defineProperty(p, "frontmost", { get: () => () => app.front === true, set: (v) => { if (v) { for (const a of mac.apps) a.front = false; app.front = true; did.push({ front: app.name }); } } });
  return p;
}
const front = () => mac.apps.find((a) => a.front);
globalThis.Application = () => ({
  applicationProcesses: { whose: (q) => mac.apps.filter((a) => (q.name ? a.name === q.name : a.front === true)).map(proc) },
  keystroke: (text) => { const a = front(); const to = (a.elements || []).find((e) => e.focused); did.push({ keys: text, app: a.name, into: to ? to.name || to.description || "" : null }); },
  keyCode: (code, opts) => did.push({ code, using: (opts && opts.using) || [], app: front().name }),
});
globalThis.delay = () => {};
const run = new Function(script + "\nreturn run;")();
let out;
try { out = run([JSON.stringify(job)]); } catch (e) { console.error(String(e)); process.exit(1); }
process.stdout.write(JSON.stringify({ out: JSON.parse(out), did }));
