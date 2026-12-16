// Walks the first screens a new owner sees (sign-up) in a real browser, light and dark, and reads every word against
// what's behind it. tests/test_signup_screen.py starts a real Luma that has met nobody and hands this its address.
// Prints one JSON report. Pictures go to the folder given.
const { chromium } = require("playwright");
const [, , url, out, restart] = process.argv;

// Every visible piece of text in the sign-up screen with its colour and the first solid colour behind it. Where what's
// behind it is a picture or a gradient, the colour can't be said and the row says so (`over`).
const READ = () => {
  const rgba = (c) => { const m = c.match(/[\d.]+/g) || []; return [+m[0] || 0, +m[1] || 0, +m[2] || 0, m.length > 3 ? +m[3] : 1]; };
  const over = (top, under) => { const a = top[3]; return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a)).concat(1); };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const behind = (e) => {
    const layers = []; let picture = false;
    for (let p = e; p; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (s.backgroundImage && s.backgroundImage !== "none" && !/^url\("data:image\/svg/.test(s.backgroundImage)) { picture = true; break; }
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    let bg = [255, 255, 255, 1];
    for (const c of layers.reverse()) bg = over(c, bg);
    return { bg, picture };
  };
  const root = document.querySelector(".signup");
  if (!root || root.hidden) return { open: false, rows: [] };
  const rows = [];
  const add = (e, text, kind) => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    if (r.width < 2 || r.height < 2 || s.visibility === "hidden" || s.display === "none") return;
    let o = 1; for (let p = e; p; p = p.parentElement) o *= parseFloat(getComputedStyle(p).opacity);
    if (o < 0.95) return;                                   // still arriving
    const at = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)));
    if (!at || !(at === e || e.contains(at) || at.contains(e))) return;   // something is over it
    const b = behind(e), ink = over(rgba(kind === "hint" ? getComputedStyle(e, "::placeholder").color : s.color), b.bg);
    const hi = Math.max(lum(ink), lum(b.bg)), lo = Math.min(lum(ink), lum(b.bg));
    rows.push({ text: text.slice(0, 60), kind, cls: (e.className || "").toString().slice(0, 30), ratio: +((hi + 0.05) / (lo + 0.05)).toFixed(2), light: +lum(ink).toFixed(2), over: b.picture, big: parseFloat(s.fontSize) >= 24 });
  };
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) { const t = n.textContent.trim(); if (t && n.parentElement.tagName !== "OPTION") add(n.parentElement, t, "words"); }
  for (const i of root.querySelectorAll("input, select")) add(i, i.value || i.placeholder || i.id, i.value ? "typed" : i.tagName === "SELECT" ? "typed" : "hint");
  // The screen's own button: can a click at its middle reach it, as it stands, with nothing scrolled for it?
  const shown = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && getComputedStyle(e).visibility !== "hidden"; };
  const sky = root.querySelector(".su-zodiac:not([hidden]) .su-go");
  const b = sky || [...root.querySelectorAll(".su-pane .su-go")].filter(shown)[0];
  let button = null;
  if (b) {
    const r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const at = x >= 0 && y >= 0 && x < innerWidth && y < innerHeight ? document.elementFromPoint(x, y) : null;
    button = { words: b.innerText.trim(), reached: Boolean(at && (at === b || b.contains(at))), y: Math.round(y), tall: innerHeight };
  }
  return { open: true, rows, text: root.innerText, button };
};

(async () => {
  const browser = await chromium.launch();
  const report = { errors: [], themes: {} };
  // The Mac app's window as it opens (1180 by 780), light and dark, and the smallest it can be made (760 by 560).
  for (const [theme, width, height] of [["light", 1180, 780], ["dark", 1180, 780], ["small", 760, 560]]) {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1, colorScheme: theme === "dark" ? "dark" : "light" });
    page.on("console", (m) => { if (m.type() === "error" && !/favicon|Failed to load resource/.test(m.text())) report.errors.push(theme + ": " + m.text()); });
    page.on("pageerror", (e) => report.errors.push(theme + ": " + e.message));
    const look = theme === "dark" ? "dark" : "light";
    await page.addInitScript((t) => { try { localStorage.setItem("luma-theme", t); } catch (_) { /* a private window */ } }, look);
    await page.goto(url, { waitUntil: "networkidle" });
    await page.evaluate((t) => { document.documentElement.dataset.theme = t; }, look);
    const steps = report.themes[theme] = [];
    const check = async (name) => {
      await page.waitForTimeout(1900);                      // the words arrive one after another
      const seen = await page.evaluate(READ);
      steps.push({ name, ...seen });
      if (out) await page.screenshot({ path: `${out}/${theme}-${name}.png` });
      return seen;
    };
    const next = () => page.locator(".signup .su-pane .su-go").first().click();
    await page.waitForSelector(".signup:not([hidden]) .su-pane", { timeout: 10000 });
    await check("1-hello");
    await next();
    await page.waitForSelector("#su-first");
    await page.fill("#su-first", "Sam"); await page.fill("#su-last", "Rivera");
    await check("2-name");
    await next();
    await page.waitForSelector(".su-sel");
    const sels = page.locator(".signup .su-pane select");
    for (let i = 0; i < await sels.count(); i++) await sels.nth(i).selectOption({ index: 3 });
    for (const box of await page.locator(".signup .su-pane input:visible").all()) { if (!(await box.inputValue())) await box.fill("1990"); }
    await check("3-birthday");
    await next();
    await page.waitForSelector(".su-zodiac:not([hidden])", { timeout: 8000 }).catch(() => {});
    await page.waitForTimeout(2600);
    const sky = await check("4-sign");
    if (await page.locator(".su-zodiac:not([hidden]) .su-go").count()) await page.locator(".su-zodiac .su-go").click();
    await page.waitForSelector(".su-zodiac", { state: "hidden", timeout: 8000 }).catch(() => {});
    await check("5-account");
    // Only the last pass goes on to the end (an account can be made once): every screen's button, at the smallest window.
    if (theme === "small") {
      await page.fill("#su-email", "sam@example.invalid"); await page.fill("#su-password", "a-made-up-password");
      // Luma restarts while the window is open with their account half typed: the window's pass is no longer good.
      if (restart) { await fetch(restart); report.restarted = true; }
      await next();
      await page.waitForTimeout(1200);
      report.refused = await page.evaluate(() => /Unauthorized device request/.test(document.body.innerText));
      report.typed = await page.evaluate(() => (document.querySelector("#su-email") || {}).value || "");
      await page.waitForSelector(".su-chip", { timeout: 15000 });
      await check("6-people");
      await next();
      await page.waitForSelector("#su-goals", { timeout: 8000 });
      await check("7-favorites");
      await next();
      await page.waitForSelector(".su-mems", { timeout: 15000 });
      await check("8-done");
      await next();
      await page.waitForTimeout(1500);
      report.closed = await page.evaluate(() => { const w = document.querySelector(".signup"); return !w || w.hidden; });
    }
    await page.close();
  }
  console.log(JSON.stringify(report));
  await browser.close();
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e).slice(0, 900) })); process.exit(0); });
