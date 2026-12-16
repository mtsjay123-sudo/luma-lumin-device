// Luma Desktop: a small window onto the Luma running on this computer.
//
// Like the ChatGPT app and its local agent server, this shell holds no smarts
// of its own. It starts Luma's runtime (Python, local model) if it isn't
// running, opens its desktop page, and gives it what a real app needs: a dock
// icon, ⌥Space to summon, downloads, and links that open the right Mac app.
// Closing the window doesn't stop Luma: it stays in the menu bar (or the system
// tray on Windows) and starts at login, so your Goals keep running.
"use strict";
const { app, BrowserWindow, Menu, Tray, nativeImage, shell, dialog, globalShortcut, ipcMain, Notification, session, powerSaveBlocker, powerMonitor, net, systemPreferences } = require("electron");
const { spawn, execFileSync } = require("node:child_process");
const fs = require("node:fs");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const setup = require("./setup");
const keepalive = require("./keepalive");

const PORT = Number(process.env.LUMA_PORT || 8095);
const ORIGIN = `http://127.0.0.1:${PORT}`;
const HOME_URL = `${ORIGIN}/desktop/`;
const SUMMON = process.platform === "darwin" ? "Alt+Space" : "Control+Alt+Space";

let win = null;
let tray = null;
let startHidden = false; // opened at login: work quietly until someone asks for the window
let runtime = null; // only set when this app started Luma, so quitting stops only what we started
let quitting = false;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const configFile = () => path.join(app.getPath("userData"), "luma.json");
function readConfig() {
  try { return JSON.parse(fs.readFileSync(configFile(), "utf8")); } catch { return {}; }
}
function writeConfig(next) {
  fs.mkdirSync(path.dirname(configFile()), { recursive: true });
  fs.writeFileSync(configFile(), JSON.stringify({ ...readConfig(), ...next }, null, 2));
}

// -------------------------------------------------------------- runtime ---
const isRuntimeDir = (dir) => Boolean(dir) && fs.existsSync(path.join(dir, "src", "luma", "cli.py"));

function findRuntime() {
  const home = os.homedir();
  const near = (base) => [path.join(base, "Luma Home Prototype Code"), base];
  const candidates = [
    process.env.LUMA_RUNTIME_DIR,
    readConfig().runtimeDir,
    ...near(path.resolve(__dirname, "..")), // run from the repository
    ...near(path.resolve(path.dirname(app.getPath("exe")), "..", "..", "..")), // Luma.app placed next to the folder
    ...["luma-lumin-device", "Desktop/luma-lumin-device", "Documents/luma-lumin-device", "Developer/luma-lumin-device", "Projects/luma-lumin-device", "code/luma-lumin-device"]
      .flatMap((p) => near(path.join(home, p))),
  ];
  return candidates.find(isRuntimeDir) || null;
}

function pythonFor(dir) {
  const venv = path.join(dir, ".venv", process.platform === "win32" ? "Scripts\\python.exe" : "bin/python");
  return fs.existsSync(venv) ? venv : process.platform === "win32" ? "python" : "python3";
}

// Which Luma is answering on the port: its build stamp and process, or null.
function running() {
  return new Promise((resolve) => {
    const req = http.get(`${ORIGIN}/api/session`, { timeout: 1500 }, (res) => {
      let body = "";
      res.on("data", (c) => { body += c; });
      res.on("end", () => { try { resolve(res.statusCode === 200 ? JSON.parse(body) : null); } catch { resolve(null); } });
    });
    req.on("error", () => resolve(null));
    req.on("timeout", () => { req.destroy(); resolve(null); });
  });
}

// This app's own build of the runtime. A fresh install gets a fresh stamp.
function buildStamp(dir) {
  try { return `${app.getVersion()}-${Math.round(fs.statSync(path.join(dir, "src", "luma", "agent", "runtime.py")).mtimeMs)}`; }
  catch { return app.getVersion(); }
}

// An older Luma left running in the background (say, after an update) would keep serving
// the old version. Stop it, so this app runs its own.
async function replaceOld(stamp) {
  const now = await running();
  if (!now || now.build === stamp) return;
  if (!now.pid && process.platform !== "win32") {
    // Older builds don't say their process: find the Python listening on Luma's port.
    try {
      const pid = Number(execFileSync("lsof", ["-ti", `tcp:${PORT}`, "-sTCP:LISTEN"], { encoding: "utf8" }).trim().split("\n")[0]);
      const name = pid ? execFileSync("ps", ["-p", String(pid), "-o", "comm="], { encoding: "utf8" }) : "";
      if (/python/i.test(name)) now.pid = pid;
    } catch { /* nothing found */ }
  }
  if (now.pid) try { process.kill(now.pid, "SIGTERM"); } catch { /* already gone */ }
  for (let i = 0; i < 20 && (await ping()); i++) await sleep(250);
  if (now.pid && (await ping())) try { process.kill(now.pid, "SIGKILL"); } catch { /* gone */ }
  for (let i = 0; i < 20 && (await ping()); i++) await sleep(250);
}

function ping() {
  return new Promise((resolve) => {
    const req = http.get(`${ORIGIN}/api/session`, { timeout: 1500 }, (res) => { res.resume(); resolve(res.statusCode === 200); });
    req.on("error", () => resolve(false));
    req.on("timeout", () => { req.destroy(); resolve(false); });
  });
}

// More memory, longer memory: 8K tokens on an 8 GB computer, 16K on 16 GB, 32K on 24 GB and up.
function contextSize() {
  const gb = os.totalmem() / 2 ** 30;
  return gb >= 24 ? 32768 : gb >= 12 ? 16384 : 8192;
}

// While Luma is in the middle of something, the computer doesn't go to sleep on it.
let awake = null;
// Luma's eyes: the vision model downloads quietly after Luma is running, so photos work soon
// without slowing the first launch. Entirely optional — Luma is fine without it.
let visionTried = false;
function fetchVisionInBackground() {
  if (visionTried || !app.isPackaged) return;
  visionTried = true;
  // The voice came with setup; Luma's eyes (the photo model) start downloading right away, in the background.
  setTimeout(() => {
    setup.ensureVoice(setupHome(), () => {}).catch(() => { /* try again next launch */ })
      .finally(() => setup.ensureVision(setupHome(), () => {}).catch(() => { /* try again next launch */ }))
      // Then the new expressive voice's tools (Apple Silicon); Luma picks it up on its own once they're there.
      .finally(() => setup.ensureNaturalVoice(setupHome(), () => {}).catch(() => { /* try again next launch */ }));
  }, 3000);
}

const alwaysOn = () => readConfig().alwaysOn !== false;
const onBattery = () => { try { return powerMonitor.isOnBatteryPower(); } catch { return false; } };

// A Luma that's there but doesn't answer is stuck: stop it, and onRuntimeExit brings it back (keepalive.afterCheck).
let misses = 0;
let startedAt = 0;
function watchForAStuckLuma() {
  setInterval(async () => {
    const child = runtime;
    const answered = child ? await ping() : true;
    const next = keepalive.afterCheck(misses, answered, { running: Boolean(child && child.exitCode === null), startedAt, now: Date.now() });
    misses = next.misses;
    if (!next.restart || child !== runtime) return;
    misses = 0;
    try { fs.appendFileSync(runtimeLog(), `\n[Luma Desktop] Luma didn't answer for two minutes; restarting it. ${new Date().toISOString()}\n`); } catch { /* the log is best effort */ }
    child.kill("SIGTERM");
    setTimeout(() => { if (child.exitCode === null) child.kill("SIGKILL"); }, 15000);
  }, keepalive.CHECK_EVERY);
}

function keepAwakeWhileWorking() {
  setInterval(() => {
    // With the window's own sign-in cookie, the same way Luma's page asks.
    const req = net.request({ url: `${ORIGIN}/api/activity`, useSessionCookies: true });
    req.on("response", (res) => {
      let body = "";
      res.on("data", (c) => { body += c; });
      res.on("end", () => {
        let busy = false;
        // Working on something, an email or reminder is due soon, or this computer is a Luma device's hands: don't let it doze off.
        try { const d = JSON.parse(body); busy = ["running", "paused"].includes(d.activity?.state) || d.due_soon === true || d.keep_awake === true; } catch { /* not ready */ }
        // "Keep Luma On All the Time" (on as it comes): plugged in, this computer doesn't go to sleep under Luma.
        const want = keepalive.stayAwake({ busy, alwaysOn: alwaysOn(), onBattery: onBattery() });
        if (want && awake === null) awake = powerSaveBlocker.start("prevent-app-suspension");
        if (!want && awake !== null) { powerSaveBlocker.stop(awake); awake = null; }
      });
    });
    req.on("error", () => {});
    req.end();
  }, 20000);
}

// If Luma's runtime ever stops on its own, start it again (a little later each time) and tell the page.
// Five stops in two minutes means something is really wrong: say so instead of looping.
let lastStart = null;
let stops = [];
const runtimeLog = () => path.join(app.getPath("userData"), "luma-runtime.log");
function logTail(lines = 40) {
  try { const text = fs.readFileSync(runtimeLog(), "utf8"); return text.split("\n").slice(-lines).join("\n"); } catch { return ""; }
}
function onRuntimeExit(child, code, signal) {
  if (child !== runtime) return;
  runtime = null;
  if (quitting || !lastStart) return;
  const now = Date.now();
  const next = keepalive.afterStop(stops, now);
  stops = next.stops;
  writeConfig({ lastStop: { at: now, code, signal, tail: logTail(30) } });
  // Stopping over and over: rest five minutes, then try again, as often as it takes. Until Dec 6 this gave up until
  // someone opened the app again, so a computer left on overnight could lose Luma for good.
  if (next.resting && win && !win.isDestroyed()) splash("failed", "Luma keeps stopping on this computer, so it's resting for five minutes and will try again. Help → Runtime Log shows why, or use Repair below.");
  setTimeout(async () => {
    if (quitting || runtime || (await ping())) return;
    const again = await startRuntime(lastStart.dir, lastStart.python, lastStart.extraEnv);
    if (again.ok && win && !win.isDestroyed()) {
      if (!win.webContents.getURL().startsWith(ORIGIN)) win.loadURL(HOME_URL);
      else win.webContents.send("luma:restarted", { code, signal });
    }
  }, next.wait);
}

// `luma` in Terminal: the same Luma from the command line (luma work "...", luma projects, luma work --device "...").
// Written once to ~/.local/bin/luma (or %APPDATA%\Luma\bin\luma.cmd), kept current, and never over someone else's `luma`.
function installTerminalCommand(dir, python, extraEnv = {}) {
  const vars = { PYTHONPATH: path.join(dir, "src"), LUMA_NODE: process.execPath };
  for (const [k, v] of Object.entries(extraEnv)) if (k.startsWith("LUMA_") && v) vars[k] = String(v);
  if (process.platform === "win32") {
    const bin = path.join(app.getPath("userData"), "bin");
    fs.mkdirSync(bin, { recursive: true });
    const lines = ["@echo off", "rem Installed by Luma Desktop: Luma in your terminal.", ...Object.entries(vars).map(([k, v]) => `set "${k}=${v}"`), `"${python}" -m luma.cli %*`];
    fs.writeFileSync(path.join(bin, "luma.cmd"), lines.join("\r\n") + "\r\n");
    return path.join(bin, "luma.cmd");
  }
  const bin = path.join(os.homedir(), ".local", "bin");
  const target = path.join(bin, "luma");
  if (fs.existsSync(target) && !fs.readFileSync(target, "utf8").includes("Installed by Luma Desktop")) return null;
  fs.mkdirSync(bin, { recursive: true });
  const q = (v) => "'" + String(v).replace(/'/g, "'\\''") + "'";
  const script = ["#!/bin/sh", "# Installed by Luma Desktop: Luma in your terminal. Try: luma work \"research my idea and make a 10-slide deck\"",
    "# It uses the Luma app's own Python and settings. Delete this file to remove it.", ...Object.entries(vars).map(([k, v]) => `export ${k}=${q(v)}`),
    `exec ${q(python)} -m luma.cli "$@"`].join("\n") + "\n";
  fs.writeFileSync(target, script, { mode: 0o755 });
  fs.chmodSync(target, 0o755);
  // Put ~/.local/bin on the PATH once (zsh is the Mac's shell; bash only if it's already set up).
  for (const rc of [".zshrc", ".bash_profile"]) {
    const file = path.join(os.homedir(), rc);
    if (rc === ".bash_profile" && !fs.existsSync(file)) continue;
    const current = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
    if (!current.includes(".local/bin")) fs.appendFileSync(file, `\n# Added by Luma Desktop: the luma command\nexport PATH="$HOME/.local/bin:$PATH"\n`);
  }
  return target;
}

async function startRuntime(dir, python = pythonFor(dir), extraEnv = {}) {
  lastStart = { dir, python, extraEnv };
  if (await ping()) return { ok: true };
  startedAt = Date.now();
  misses = 0;
  const log = fs.openSync(runtimeLog(), "a");
  runtime = spawn(python, ["-m", "luma.cli", "serve", "--port", String(PORT)], {
    // PYTHONPATH lets it run straight from the folder even without an installed .venv.
    // LUMA_WHISPER_DOWNLOAD: fetch the speech model once, so you can talk to Luma.
    // LUMA_CONTEXT_SIZE: how much of the conversation Luma can keep in mind at once, sized to this computer's memory.
    // A public build answers only beside a Luma device (lumaNeedsDevice in package.json; luma.agent.needs_device). Builds
    // made today leave it off, so the owner and testers use Luma on a Mac now.
    cwd: dir, env: { LUMA_NEEDS_DEVICE: require("./package.json").lumaNeedsDevice === true ? "1" : "", LUMA_APP_BUILD: buildStamp(dir), LUMA_CONTEXT_SIZE: String(contextSize()), LUMA_VISION_DIR: setup.visionDir(setupHome()), LUMA_TTS_MODEL_PATH: path.join(setup.voiceDir(setupHome()), "kokoro-v1.0.int8.onnx"), LUMA_TTS_VOICES_PATH: path.join(setup.voiceDir(setupHome()), "voices-v1.0.bin"), LUMA_VOICE_ENV: setup.naturalVoiceEnv(setupHome()), LUMA_NATURAL_DIR: setup.naturalVoiceDir(setupHome()), LUMA_NODE: process.execPath, ...process.env, ...extraEnv, PYTHONUNBUFFERED: "1", LUMA_WHISPER_DOWNLOAD: "1", PYTHONPATH: [path.join(dir, "src"), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) },
    stdio: ["ignore", log, log], windowsHide: true,
  });
  const child = runtime;
  child.on("exit", (code, signal) => onRuntimeExit(child, code, signal));
  try { installTerminalCommand(dir, python, { ...extraEnv, LUMA_TTS_MODEL_PATH: path.join(setup.voiceDir(setupHome()), "kokoro-v1.0.int8.onnx"), LUMA_TTS_VOICES_PATH: path.join(setup.voiceDir(setupHome()), "voices-v1.0.bin"), LUMA_VISION_DIR: setup.visionDir(setupHome()), LUMA_CONTEXT_SIZE: String(contextSize()) }); }
  catch (error) { console.error("Couldn't set up the luma terminal command:", error.message); }
  // The first start loads the model; give it time.
  for (let i = 0; i < 240; i++) {
    if (await ping()) return { ok: true };
    if (!runtime) return { ok: false, reason: "Luma stopped while starting. Help → Runtime Log shows why." };
    await sleep(500);
  }
  return { ok: false, reason: "Luma is taking too long to start." };
}

// Luma's runtime ships inside the app; its Python, tools and brain arrive on first launch.
const bundledRuntime = () => path.join(process.resourcesPath || "", "luma");
const setupHome = () => path.join(app.getPath("userData"), "runtime");
const hasVenv = (dir) => fs.existsSync(path.join(dir, ".venv"));
let booting = false;

async function boot() {
  if (booting) return;
  booting = true;
  try {
    splash("starting");
    const dev = findRuntime();
    const ownDev = dev && (hasVenv(dev) || !app.isPackaged || readConfig().runtimeDir === dev);
    if (app.isPackaged && !ownDev && isRuntimeDir(bundledRuntime())) await replaceOld(buildStamp(bundledRuntime()));
    if (await ping()) return win.loadURL(HOME_URL);
    let started;
    if (ownDev) {
      started = await startRuntime(dev); // a developer's own Luma folder
    } else if (isRuntimeDir(bundledRuntime())) {
      if (setup.needsSetup(setupHome())) splash("setup");
      let ready;
      try { ready = await setup.ensure(setupHome(), (p) => win?.webContents.send("luma:setup", p)); }
      catch (error) { return splash("failed", error.message); }
      splash("starting");
      started = await startRuntime(bundledRuntime(), ready.python, ready.env);
    } else {
      return splash("missing");
    }
    if (started.ok) return win.loadURL(HOME_URL);
    splash("failed", started.reason);
  } finally {
    booting = false;
  }
}

function splash(state, detail = "") {
  win.loadFile(path.join(__dirname, "splash.html"), { query: { state, detail } });
}

// ---------------------------------------------------------------- glass ---
// See-through, like Vision Pro: the window stops frosting what's behind it, so a movie or
// another app stays visible while you work. The page paints thin panels whose fill follows
// clarity (0–90%: how much shows through); Float on top keeps Luma over that video.
//   Mac: always a transparent window; vibrancy on = frosted glass, off = clear.
//   Windows: Electron can't make a framed window see-through per pixel, so the whole window
//     fades by clarity instead; acrylic behind the title bar for glass, none for clear.
//   Linux: transparency is fixed when a window is made, so switching makes a fresh one.
const GLASS = { mode: "clear", clarity: 55, onTop: false };  // see-through from the start
// Only exactly { mode: "glass"|"clear", clarity: 0–90, onTop: bool }; anything else is refused.
function cleanGlass(g) {
  if (!g || typeof g !== "object" || Array.isArray(g) || Object.keys(g).some((k) => !(k in GLASS))) return null;
  const { mode, clarity, onTop } = g;
  if ((mode !== "glass" && mode !== "clear") || typeof onTop !== "boolean") return null;
  if (typeof clarity !== "number" || !Number.isFinite(clarity) || clarity < 0 || clarity > 90) return null;
  return { mode, clarity: Math.round(clarity), onTop };
}
const savedGlass = () => cleanGlass(readConfig().glass) || { ...GLASS };
const wantsTransparent = (g) => process.platform === "darwin" || (process.platform === "linux" && g.mode === "clear");
let winTransparent = false;

function applyGlass(w, g, was = null) {
  if (!w || w.isDestroyed()) return;
  const clear = g.mode === "clear";
  if (!was || was.mode !== g.mode) {
    if (process.platform === "darwin") w.setVibrancy(clear ? null : "under-window");
    if (process.platform === "win32" && typeof w.setBackgroundMaterial === "function") w.setBackgroundMaterial(clear ? "none" : "acrylic");
  }
  if (process.platform === "win32") w.setOpacity(clear ? 1 - (g.clarity / 100) * 0.55 : 1);
  if (!was || was.onTop !== g.onTop) {
    w.setAlwaysOnTop(g.onTop, "floating");
    // On every desktop too; skipTransformProcessType keeps the Dock icon where it is.
    if (process.platform !== "win32") w.setVisibleOnAllWorkspaces(g.onTop, { skipTransformProcessType: true });
  }
}

function setGlass(next) {
  const was = savedGlass();
  writeConfig({ glass: next });
  if (win && !win.isDestroyed() && wantsTransparent(next) !== winTransparent) rebuildWindow();
  else applyGlass(win, next, was);
  if (was.mode !== next.mode || was.onTop !== next.onTop) buildMenu();
  return next;
}
// From the app's menu: the page hears about it too.
const glassFromMenu = (change) => { const next = setGlass({ ...savedGlass(), ...change }); if (win && !win.isDestroyed()) win.webContents.send("luma:glass", next); };

// ----------------------------------------------------------- web browsing ---
// The Browser page and Watch use real Chromium inside the window. They share one profile
// (so you sign in once), look like ordinary Chrome to websites, and only show web pages.
const WEB_PARTITION = "persist:luma-web";
let webReady = false;
function webSession() {
  const ses = session.fromPartition(WEB_PARTITION);
  if (webReady) return ses;
  webReady = true;
  ses.setUserAgent(ses.getUserAgent().replace(/\s(?:luma-desktop|Luma|Electron)\/\S+/gi, ""));
  // Video can go full screen and pages can copy; a site asking for your camera, mic or location is told no.
  const allowed = new Set(["fullscreen", "clipboard-sanitized-write", "pointerLock"]);
  ses.setPermissionRequestHandler((_wc, permission, callback) => callback(allowed.has(permission)));
  ses.setPermissionCheckHandler((_wc, permission) => allowed.has(permission));
  ses.on("will-download", (_event, item) => { item.setSavePath(uniquePath(app.getPath("downloads"), item.getFilename())); });
  return ses;
}
app.on("web-contents-created", (_event, contents) => {
  if (contents.getType() !== "webview") return;
  // A link that opens a new tab opens right here; a sign-in popup (Google, Apple) gets its own small window.
  contents.setWindowOpenHandler(({ url, features }) => {
    if (!/^https?:/i.test(url)) { if (/^(mailto|sms|tel|facetime):/i.test(url)) shell.openExternal(url); return { action: "deny" }; }
    if (features && /width|height|popup/i.test(features)) {
      return { action: "allow", overrideBrowserWindowOptions: { width: 520, height: 680, autoHideMenuBar: true,
        webPreferences: { partition: WEB_PARTITION, contextIsolation: true, sandbox: true, nodeIntegration: false } } };
    }
    contents.loadURL(url);
    return { action: "deny" };
  });
  contents.on("will-navigate", (event, url) => {
    if (/^https?:/i.test(url)) return;
    event.preventDefault();
    if (/^(mailto|sms|tel|facetime):/i.test(url)) shell.openExternal(url);
  });
});
// Sign-ins move between this browser and Luma's own (Playwright's cookie shape on the wire).
const SAME_TO_PW = { no_restriction: "None", lax: "Lax", strict: "Strict" };
const SAME_FROM_PW = { None: "no_restriction", Lax: "lax", Strict: "strict" };
function cookieOut(c) {
  const domain = c.hostOnly ? String(c.domain || "").replace(/^\./, "") : (String(c.domain || "").startsWith(".") ? c.domain : "." + c.domain);
  const sameSite = SAME_TO_PW[c.sameSite] || "Lax";
  return { name: c.name, value: c.value, domain, path: c.path || "/", expires: c.session || !c.expirationDate ? -1 : Math.round(c.expirationDate),
    httpOnly: Boolean(c.httpOnly), secure: Boolean(c.secure), sameSite: sameSite === "None" && !c.secure ? "Lax" : sameSite };
}
function cookieIn(c) {
  if (!c || typeof c.name !== "string" || typeof c.value !== "string" || !c.name || c.value.length > 4096) return null;
  const domain = String(c.domain || "").toLowerCase(), host = domain.replace(/^\./, "");
  if (!/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(host) || /^[\d.]+$/.test(host)) return null;
  const pathPart = typeof c.path === "string" && c.path.startsWith("/") ? c.path : "/";
  const out = { url: (c.secure ? "https://" : "http://") + host + pathPart, name: c.name, value: c.value, path: pathPart, secure: Boolean(c.secure),
    httpOnly: Boolean(c.httpOnly), sameSite: SAME_FROM_PW[c.sameSite] || "lax" };
  if (domain.startsWith(".")) out.domain = domain;
  if (Number(c.expires) > 0) out.expirationDate = Number(c.expires);
  return out;
}

// --------------------------------------------------------------- window ---
// The small card that sits beside System Settings while macOS waits for the owner to let Luma use this Mac
// (Privacy & Security, Accessibility). It says the one thing to do, offers Luma's own app to drag into the list on a
// Mac that didn't add it, and closes by itself once macOS says yes. It can't switch anything: that's theirs.
let accessHelp = null;
function appBundle() { return path.resolve(process.execPath, "..", "..", ".."); }   // …/Luma.app from …/Luma.app/Contents/MacOS/Luma
function showAccessHelp() {
  if (process.platform !== "darwin") return;
  if (accessHelp && !accessHelp.isDestroyed()) return accessHelp.showInactive();
  const { screen } = require("electron");
  const area = screen.getPrimaryDisplay().workArea, width = 360, height = 168;
  accessHelp = new BrowserWindow({
    width, height, x: Math.round(area.x + (area.width - width) / 2), y: Math.round(area.y + area.height - height - 40),
    frame: false, resizable: false, maximizable: false, minimizable: false, fullscreenable: false, alwaysOnTop: true, skipTaskbar: true, show: false,
    backgroundColor: "#0b0c0f", roundedCorners: true,
    webPreferences: { preload: path.join(__dirname, "access-preload.js"), contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  accessHelp.loadFile(path.join(__dirname, "access.html"));
  accessHelp.once("ready-to-show", () => { if (accessHelp && !accessHelp.isDestroyed()) accessHelp.showInactive(); });
  const watch = setInterval(() => {
    if (!accessHelp || accessHelp.isDestroyed()) return clearInterval(watch);
    if (systemPreferences.isTrustedAccessibilityClient(false)) { clearInterval(watch); accessHelp.close(); }
  }, 1000);
  accessHelp.on("closed", () => { clearInterval(watch); accessHelp = null; });
}

function createWindow({ bounds, url } = {}) {
  const glass = savedGlass();
  winTransparent = wantsTransparent(glass);
  const w = win = new BrowserWindow({
    width: 1180,
    height: 780,
    ...bounds,
    minWidth: 760,
    minHeight: 560,
    title: "Luma",
    show: false,
    // A transparent window lets See-through show what's behind Luma (the page paints the glass).
    ...(winTransparent ? { transparent: true, backgroundColor: "#00000000" } : { backgroundColor: "#0b0a0c" }),
    ...(process.platform === "darwin" ? { vibrancy: "under-window", visualEffectState: "active" } : {}),
    titleBarStyle: process.platform === "darwin" ? "hiddenInset" : "default",
    trafficLightPosition: { x: 28, y: 28 },
    icon: path.join(__dirname, "build", "icon.png"),
    // backgroundThrottling off: Luma's page keeps checking in while hidden, so news still notifies you.
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: true, backgroundThrottling: false,
      // The Browser page and Watch are real browsers in the window (<webview>), locked down in will-attach-webview.
      webviewTag: true,
      // Luma answers out loud after "Hey Luma" too, without waiting for a click first.
      autoplayPolicy: "no-user-gesture-required" },
  });
  applyGlass(w, glass);
  w.once("ready-to-show", () => { if (!startHidden) w.show(); });
  w.on("close", (event) => {
    // Closing the window keeps Luma working in the menu bar or tray (⌥Space brings it back).
    if (quitting || !(tray || process.platform === "darwin")) return;
    event.preventDefault();
    w.hide();
    stillHereOnce();
  });

  // Only Luma's own pages load in the window. Everything else opens where it belongs:
  // sms: in Messages, mailto: in Mail, web links in the browser.
  const openOutside = (url) => { if (/^(https?|sms|mailto|tel|facetime):/i.test(url)) shell.openExternal(url); };
  w.webContents.setWindowOpenHandler(({ url }) => { openOutside(url); return { action: "deny" }; });
  w.webContents.on("will-navigate", (event, url) => {
    if (url.startsWith(ORIGIN + "/") || url.startsWith("file://") || onDevice(url)) return;
    event.preventDefault();
    openOutside(url);
  });
  // The page's own browsers: web pages only, no Node, no preload, their own signed-in profile.
  w.webContents.on("will-attach-webview", (event, prefs, params) => {
    for (const key of Object.keys(prefs)) if (/preload/i.test(key)) delete prefs[key];
    Object.assign(prefs, { nodeIntegration: false, nodeIntegrationInSubFrames: false, contextIsolation: true, sandbox: true, webSecurity: true, allowRunningInsecureContent: false, plugins: false });
    params.partition = WEB_PARTITION;
    if (!/^(https?:\/\/|about:blank$)/i.test(params.src || "about:blank")) event.preventDefault();
  });
  // If the page itself ever crashes or hangs, bring it back instead of leaving a blank window.
  w.webContents.on("render-process-gone", (_e, details) => {
    if (w !== win || details.reason === "clean-exit") return;
    setTimeout(() => { if (!w.isDestroyed()) w.loadURL(HOME_URL); }, 600);
  });
  let hung = null;
  w.on("unresponsive", () => { hung = setTimeout(() => { if (!w.isDestroyed()) w.webContents.reload(); }, 8000); });
  w.on("responsive", () => { clearTimeout(hung); hung = null; });
  w.webContents.on("did-fail-load", (_e, code, _desc, url) => {
    if (w !== win || code === -3) return;
    if (url.startsWith(ORIGIN)) setTimeout(boot, 1500);
    else if (onDevice(url)) w.loadURL(HOME_URL);  // the device went away: carry on with this computer's Luma
  });

  if (url) w.loadURL(url); else boot();
}

// A fresh window in the same place, on the same page; the old one goes once the new one shows.
function rebuildWindow() {
  const old = win;
  const url = old.webContents.getURL();
  createWindow({ bounds: old.getBounds(), url: url.startsWith(ORIGIN + "/") ? url : null });
  win.once("ready-to-show", () => { if (!old.isDestroyed()) old.destroy(); });
}

function summon() {
  startHidden = false;
  if (!win) return createWindow();
  if (win.isVisible() && win.isFocused()) return win.hide();
  win.show();
  win.focus();
  tellPage("luma-summon"); // with Stay in conversation on, Luma is listening as soon as it's up
}
// Luma's page hears about it (an event on its window), if it's the page that's open.
function tellPage(name) {
  if (win?.webContents.getURL().startsWith(HOME_URL)) win.webContents.executeJavaScript(`window.dispatchEvent(new Event(${JSON.stringify(name)}))`).catch(() => {});
}
// Start talking: from the menu bar icon, or the Voice menu.
function talk() {
  startHidden = false;
  if (!win) createWindow();
  win.show();
  win.focus();
  tellPage("luma-talk");
}

// ------------------------------------------------------------ downloads ---
function uniquePath(dir, name) {
  const ext = path.extname(name);
  const base = path.basename(name, ext);
  let candidate = path.join(dir, name);
  for (let i = 1; fs.existsSync(candidate); i++) candidate = path.join(dir, `${base} (${i})${ext}`);
  return candidate;
}

// ----------------------------------------------------------------- menu ---
// Luma Desktop switches views by its address hash, without reloading.
const showView = (view) => () => {
  startHidden = false;
  if (!win) createWindow();
  win.show();
  win.focus();
  if (win.webContents.getURL().startsWith(HOME_URL)) win.webContents.executeJavaScript(`location.hash = ${JSON.stringify(view)}`);
  else if (!booting) win.loadURL(HOME_URL + "#" + view);
};

function buildMenu() {
  const isMac = process.platform === "darwin";
  const go = (url) => () => { if (win) { win.show(); win.loadURL(url); } };
  const show = showView;
  const glass = savedGlass();
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    ...(isMac ? [{ role: "appMenu" }] : []),
    { label: "File", submenu: [{ label: "New Conversation", accelerator: "CmdOrCtrl+N", click: () => win?.webContents.executeJavaScript("document.dispatchEvent(new KeyboardEvent('keydown',{key:'n',metaKey:true,ctrlKey:true}))") }, { type: "separator" }, isMac ? { role: "close" } : { role: "quit" }] },
    { role: "editMenu" },
    { label: "View", submenu: [
      { label: "Main Chat", accelerator: "CmdOrCtrl+1", click: show("chat") },
      // The page itself handles ⌘⇧Space (in any view and any chat); this just shows it.
      { label: "Talk to Luma", accelerator: "CmdOrCtrl+Shift+Space", registerAccelerator: false, click: talk },
      { label: "Feed", accelerator: "CmdOrCtrl+2", click: show("feed") },
      { label: "Ideas", accelerator: "CmdOrCtrl+3", click: show("ideas") },
      { label: "Goals", accelerator: "CmdOrCtrl+4", click: show("goals") },
      { label: "Library", accelerator: "CmdOrCtrl+5", click: show("library") },
      { type: "separator" },
      { label: "Apps", accelerator: "CmdOrCtrl+,", click: show("apps") },
      { label: "Rules", click: show("rules") },
      { label: "All Controls", accelerator: "CmdOrCtrl+9", click: go(`${ORIGIN}/`) },
      { type: "separator" },
      { label: "See-Through", type: "checkbox", checked: glass.mode === "clear", click: (item) => glassFromMenu({ mode: item.checked ? "clear" : "glass" }) },
      { label: "Float on Top", type: "checkbox", checked: glass.onTop, click: (item) => glassFromMenu({ onTop: item.checked }) },
      { type: "separator" }, { role: "reload" }, { role: "togglefullscreen" },
      ...(app.isPackaged ? [] : [{ role: "toggleDevTools" }]),
    ] },
    { role: "windowMenu" },
    { role: "help", submenu: [
      { label: "Where Luma Keeps Its Folder…", click: chooseFolder },
      { label: "Runtime Log", click: () => shell.openPath(path.join(app.getPath("userData"), "luma-runtime.log")) },
    ] },
  ]));
}

// ------------------------------------------------------------ Luma Link ---
// The window can open your Luma device's own Luma over Wi-Fi. Only the device paired from Settings
// (its address and its certificate's fingerprint, pinned at pairing) is ever trusted.
const linkedDevice = () => { const d = readConfig().device; return d && /^https:\/\/[\w.-]+:\d{2,5}$/.test(d.origin || "") && /^sha256\//.test(d.fingerprint || "") ? d : null; };
const onDevice = (url) => { const d = linkedDevice(); return Boolean(d && String(url || "").startsWith(d.origin + "/")); };
app.on("certificate-error", (event, _contents, url, _error, certificate, callback) => {
  const d = linkedDevice();
  if (d && String(url).startsWith(d.origin + "/") && certificate.fingerprint === d.fingerprint) { event.preventDefault(); callback(true); return; }
  callback(false);
});

// ----------------------------------------------------- menu bar / tray ---
const LOGIN_ARGS = ["--hidden"];
const canStartAtLogin = process.platform === "darwin" || process.platform === "win32";
const startsAtLogin = () => canStartAtLogin && app.getLoginItemSettings({ args: LOGIN_ARGS }).openAtLogin;
function setStartAtLogin(on) {
  if (!canStartAtLogin) return;
  app.setLoginItemSettings({ openAtLogin: on, args: LOGIN_ARGS });
  writeConfig({ loginChosen: true });
}

function createTray() {
  const isMac = process.platform === "darwin";
  try {
    const image = nativeImage.createFromPath(path.join(__dirname, "build", isMac ? "trayTemplate.png" : "tray.png"));
    if (isMac) image.setTemplateImage(true);
    tray = new Tray(image);
  } catch (error) {
    console.warn("No menu bar icon:", error.message);
    tray = null;
    return;
  }
  tray.setToolTip("Luma");
  const refresh = () => tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open Luma", accelerator: SUMMON, registerAccelerator: false, click: showView("chat") },
    { label: "Talk to Luma", click: talk },
    { label: "Feed", click: showView("feed") },
    { label: "Goals", click: showView("goals") },
    { type: "separator" },
    ...(canStartAtLogin ? [{ label: "Start Luma When I Log In", type: "checkbox", checked: startsAtLogin(), click: (item) => { setStartAtLogin(item.checked); refresh(); } }] : []),
    // Plugged in, the computer doesn't sleep under Luma; on battery it sleeps as it would (keepalive.stayAwake).
    { label: "Keep Luma On All the Time", type: "checkbox", checked: alwaysOn(), click: (item) => { writeConfig({ alwaysOn: item.checked }); refresh(); } },
    { type: "separator" },
    { label: "Quit Luma", click: () => app.quit() },
  ]));
  refresh();
  // Windows and Linux: a click on the tray icon opens Luma (on a Mac it opens the menu).
  if (!isMac) tray.on("click", summon);
}

function stillHereOnce() {
  // The first time the window closes on Windows, say where Luma went.
  if (process.platform === "darwin" || readConfig().trayHintShown) return;
  writeConfig({ trayHintShown: true });
  if (Notification.isSupported()) new Notification({ title: "Luma is still here", body: "It keeps working on your Goals. Click Luma in the tray, or press Ctrl+Alt+Space." }).show();
}

async function chooseFolder() {
  const result = await dialog.showOpenDialog(win, { title: "Where is Luma?", message: "Choose the luma-lumin-device folder (or its “Luma Home Prototype Code” folder).", properties: ["openDirectory"] });
  if (result.canceled || !result.filePaths[0]) return false;
  const picked = result.filePaths[0];
  const dir = [picked, path.join(picked, "Luma Home Prototype Code")].find(isRuntimeDir);
  if (!dir) { dialog.showMessageBox(win, { type: "warning", message: "That folder doesn't have Luma in it.", detail: "Pick the folder that contains “Luma Home Prototype Code”." }); return false; }
  writeConfig({ runtimeDir: dir });
  boot();
  return true;
}

// ------------------------------------------------------------ lifecycle ---
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", summon);
  app.whenReady().then(() => {
    keepAwakeWhileWorking();
    watchForAStuckLuma();
    fetchVisionInBackground();
    app.setName("Luma");
    buildMenu();
    // First launch: start at login, so Goals run every day (switch it off from the menu bar icon).
    if (canStartAtLogin && app.isPackaged && !readConfig().loginChosen) setStartAtLogin(true);
    startHidden = process.argv.includes("--hidden") || (process.platform === "darwin" && app.getLoginItemSettings().wasOpenedAtLogin);
    createTray();
    // Only Luma's own pages (the splash and the local desktop page) may ask for these.
    const trusted = (event) => { const url = event.senderFrame?.url || ""; return url.startsWith("file://") || url.startsWith(ORIGIN + "/"); };
    ipcMain.handle("luma:choose-folder", (event) => trusted(event) && chooseFolder());
    ipcMain.handle("luma:retry", (event) => { if (!trusted(event)) return false; boot(); return true; });
    // Repair: stop Luma, reinstall its tools on the next start (its brain file is checked again too), start fresh.
    ipcMain.handle("luma:repair", async (event) => {
      if (!trusted(event)) return false;
      lastStart = null;  // stopping on purpose: no automatic restart
      stops = [];
      if (runtime) { const r = runtime; runtime = null; r.kill("SIGTERM"); }
      for (let i = 0; i < 20 && (await ping()); i++) await sleep(250);
      try { setup.forgetInstall(setupHome()); } catch { /* nothing installed yet */ }
      boot();
      return true;
    });
    // See-through: only the desktop page in Luma's own window, and only valid values (cleanGlass).
    const fromHome = (event) => event.sender === win?.webContents && ((event.senderFrame?.url || "").startsWith(HOME_URL) || onDevice(event.senderFrame?.url));
    // Open the paired device's Luma in this window, or come back to this computer's.
    ipcMain.handle("luma:use-device", (event, entry) => {
      if (!fromHome(event) || !entry) return false;
      const origin = String(entry.origin || ""), fingerprint = String(entry.fingerprint || ""), url = String(entry.url || "");
      if (!/^https:\/\/(?:10|172|192)\.[\d.]+:\d{2,5}$|^https:\/\/127\.0\.0\.1:\d{2,5}$/.test(origin) || !/^sha256\/[A-Za-z0-9+/=]{40,}$/.test(fingerprint) || !url.startsWith(origin + "/link/enter?")) return false;
      writeConfig({ device: { origin, fingerprint, prefer: true } });
      win.loadURL(url);
      return true;
    });
    ipcMain.handle("luma:use-local", (event) => {
      if (!fromHome(event)) return false;
      const d = readConfig().device;
      if (d) writeConfig({ device: { ...d, prefer: false } });
      win.loadURL(HOME_URL);
      return true;
    });
    ipcMain.handle("luma:device-pref", (event) => (fromHome(event) ? Boolean(linkedDevice()?.prefer) : false));
    // The window's own browser: its cookies for one site (to share a sign-in with Luma's browser), or new ones from it.
    ipcMain.handle("luma:web-cookies-get", async (event, url) => {
      if (!fromHome(event) || typeof url !== "string" || !/^https?:\/\//i.test(url)) return [];
      try { return (await webSession().cookies.get({ url })).slice(0, 400).map(cookieOut); } catch { return []; }
    });
    ipcMain.handle("luma:web-cookies-set", async (event, list) => {
      if (!fromHome(event) || !Array.isArray(list)) return 0;
      let n = 0;
      for (const c of list.slice(0, 400)) {
        const cookie = cookieIn(c);
        if (!cookie) continue;
        try { await webSession().cookies.set(cookie); n++; } catch { /* a cookie the site wouldn't take */ }
      }
      return n;
    });
    ipcMain.handle("luma:glass-get", (event) => (fromHome(event) ? cleanGlass(readConfig().glass) : null));
    ipcMain.handle("luma:glass-set", (event, g) => { const next = fromHome(event) && cleanGlass(g); return next ? setGlass(next) : null; });
    // "Hey Luma" brings the window up.
    // Lock Luma with Touch ID: the page asks, the Mac checks the fingerprint, the page only learns yes or no.
    // Instant control needs macOS to trust this app (Accessibility). The page asks; macOS shows its own prompt, which
    // also puts Luma in that list, and the page of System Settings opens. The switch itself is the owner's to flip.
    ipcMain.handle("luma:mac-access", (event, ask) => {
      if (!fromHome(event) || process.platform !== "darwin") return null;
      const ok = systemPreferences.isTrustedAccessibilityClient(ask === true);
      if (ask === true && !ok) {
        shell.openExternal("x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility").catch(() => {});
        try { showAccessHelp(); } catch { /* the page of System Settings still opened */ }
      }
      return ok;
    });
    // The card's two asks: hand Luma's own app to a drag (for a Mac that didn't list it), and close.
    ipcMain.on("luma:access-drag", async (event) => {
      if (!accessHelp || accessHelp.isDestroyed() || event.sender !== accessHelp.webContents) return;
      try { event.sender.startDrag({ file: appBundle(), icon: await app.getFileIcon(appBundle(), { size: "normal" }) }); } catch { /* nothing to drag: the list has it, or they add it with + */ }
    });
    ipcMain.on("luma:access-close", (event) => { if (accessHelp && !accessHelp.isDestroyed() && event.sender === accessHelp.webContents) accessHelp.close(); });
    ipcMain.handle("luma:can-lock", (event) => fromHome(event) && process.platform === "darwin" && systemPreferences.canPromptTouchID());
    ipcMain.handle("luma:unlock", async (event) => {
      if (!fromHome(event) || process.platform !== "darwin" || !systemPreferences.canPromptTouchID()) return false;
      try { await systemPreferences.promptTouchID("unlock Luma"); return true; } catch { return false; }
    });
    ipcMain.handle("luma:show", (event) => { if (!trusted(event) || !win) return false; startHidden = false; win.show(); win.focus(); return true; });
    session.defaultSession.on("will-download", (_event, item) => {
      item.setSavePath(uniquePath(app.getPath("downloads"), item.getFilename()));
      item.once("done", async (_e, state) => {
        if (state !== "completed") return;
        const file = item.getSavePath();
        if (Notification.isSupported()) new Notification({ title: "Saved to Downloads", body: path.basename(file) }).show();
        // Decks and documents open right away: PowerPoint if it's installed, otherwise Keynote on a Mac.
        if (/\.(pptx|key|docx|pdf|xlsx)$/i.test(file)) {
          const keynote = "/Applications/Keynote.app", powerpoint = "/Applications/Microsoft PowerPoint.app";
          if (process.platform === "darwin" && /\.pptx$/i.test(file) && !fs.existsSync(powerpoint) && fs.existsSync(keynote)) {
            spawn("open", ["-a", keynote, file], { detached: true, stdio: "ignore" }).unref();
            return;
          }
          if (!(await shell.openPath(file))) return; // opened with its usual app
        }
        shell.showItemInFolder(file);
      });
    });
    webSession();
    createWindow();
    if (!globalShortcut.register(SUMMON, summon)) console.warn(`Couldn't register ${SUMMON}`);
    app.on("activate", () => { if (!win) createWindow(); else win.show(); });
  });
  app.on("before-quit", () => { quitting = true; });
  app.on("will-quit", () => {
    globalShortcut.unregisterAll();
    if (runtime) runtime.kill("SIGTERM");
  });
  // With a menu bar or tray icon Luma keeps working after its window closes; Quit Luma stops it.
  app.on("window-all-closed", () => { if (!tray && process.platform !== "darwin") app.quit(); });
}
