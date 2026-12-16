// The card beside System Settings (desktop/access.html): it ships with the app, asks the app for two things only, and
// its page loads nothing from anywhere. Electron isn't here, so what a window does is not tested: only what can be read.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const read = (name) => readFileSync(new URL("../desktop/" + name, import.meta.url), "utf8");

test("the card's three files are packed with the app", () => {
  const files = JSON.parse(read("package.json")).build.files;
  for (const f of ["access.html", "access.js", "access-preload.js"]) assert.ok(files.includes(f), f);
});

test("the card may ask for a drag and a close, and nothing else", () => {
  const asks = [...read("access-preload.js").matchAll(/ipcRenderer\.(\w+)\("([^"]+)"/g)].map((m) => m[1] + " " + m[2]);
  assert.deepEqual(asks.sort(), ["send luma:access-close", "send luma:access-drag"]);
  const main = read("main.js");
  for (const channel of ["luma:access-drag", "luma:access-close"]) {
    const at = main.indexOf(`ipcMain.on("${channel}"`);
    assert.ok(at > 0, channel);
    assert.match(main.slice(at, at + 260), /event\.sender [!=]== accessHelp\.webContents/, channel + " is taken only from the card itself");
  }
});

test("only Luma's own app can be dragged, never a path a page names", () => {
  const main = read("main.js");
  const drag = main.slice(main.indexOf('ipcMain.on("luma:access-drag"'), main.indexOf('ipcMain.on("luma:access-close"'));
  assert.match(drag, /startDrag\(\{ file: appBundle\(\)/);
  assert.doesNotMatch(drag, /async \(event, /, "the handler takes nothing from the page");
});

test("the page loads nothing from outside and says the one step", () => {
  const page = read("access.html");
  assert.match(page, /default-src 'none'/);
  assert.doesNotMatch(page, /https?:\/\//);
  assert.match(page, /Find Luma in the list and switch it on/);
  assert.match(page, /Not in the list\? Drag this into it\./);
});

test("macOS is asked only from Luma's own window, and the switch is never flipped by the app", () => {
  const main = read("main.js");
  const ask = main.slice(main.indexOf('ipcMain.handle("luma:mac-access"'), main.indexOf('ipcMain.on("luma:access-drag"'));
  assert.match(ask, /if \(!fromHome\(event\) \|\| process\.platform !== "darwin"\) return null;/);
  assert.doesNotMatch(main, /tccutil|TCC\.db|sqlite/i);
});

test("the Mac app is Luma to macOS, and may ask to control other apps", () => {
  // Found Dec 16: the app had no words for macOS's "wants to control" question and no entitlement to send it, so
  // instant control from the built app would have been refused with nothing asked.
  const build = JSON.parse(read("package.json")).build;
  assert.equal(build.appId, "Luma.Home");
  assert.equal(build.productName, "Luma");
  assert.match(build.mac.extendInfo.NSAppleEventsUsageDescription, /only when you ask/);
  assert.match(read("build/entitlements.mac.plist"), /com\.apple\.security\.automation\.apple-events<\/key>\s*<true\/>/);
  assert.doesNotMatch(read("package.json") + read("main.js") + read("access.html"), /claude/i);
});
