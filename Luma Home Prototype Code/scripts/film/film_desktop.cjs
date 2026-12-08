const { chromium } = require("playwright");
const out = process.argv[2], base = "http://127.0.0.1:8791";
const wait = (p, ms) => p.waitForTimeout(ms);
async function say(p, text, after = 2600) {
  const box = p.locator("#input"); await box.click(); await box.pressSequentially(text, { delay: 38 }); await wait(p, 350);
  await p.keyboard.press("Enter"); await wait(p, after);
}
async function glide(p, dy, steps = 14) { for (let i = 0; i < steps; i++) { await p.mouse.wheel(0, dy / steps); await wait(p, 45); } }
async function press(p, sel, after = 2200) { const el = p.locator(sel).first(); if (await el.count() && await el.isVisible()) { await el.hover(); await wait(p, 250); await el.click({ timeout: 4000 }).catch(() => {}); await wait(p, after); return true; } return false; }
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: "dark", recordVideo: { dir: out, size: { width: 1440, height: 900 } } });
  const p = await ctx.newPage();
  await p.goto(base + "/desktop/", { waitUntil: "networkidle" }); await wait(p, 2500);
  await p.mouse.move(700, 500); await glide(p, 520); await wait(p, 1800); await glide(p, -520); await wait(p, 900);       // the home: chats, memory, your Luma
  await say(p, "set a timer for 10 minutes");
  await say(p, "add oat milk and bread to my shopping list");
  await say(p, "remind me to call mom at six thirty");
  await say(p, "what's my sister's name");
  await say(p, "what's 18% of 240", 3000);
  await press(p, '[data-view="identity"]', 2600);                     // Memory
  await press(p, "#deck-next, .mem-rail button:last-child", 900); await wait(p, 600);
  await p.mouse.move(800, 500); await glide(p, 500); await wait(p, 1800); await glide(p, -500);
  await press(p, '[data-view="goals"]', 2600);
  await press(p, '[data-view="work"]', 2800);
  await press(p, "#nav-more", 900);
  for (const v of ["projects", "library", "apps"]) await press(p, `[data-view="${v}"]`, 2200);
  await press(p, "#open-settings", 2200);
  await p.mouse.move(800, 500); await glide(p, 700, 20); await wait(p, 1500);
  const row = p.locator("#settings .row", { hasText: "Connect your TV" }).first();
  if (await row.count()) { await row.scrollIntoViewIfNeeded().catch(() => {}); await wait(p, 600); await row.locator("button").click({ timeout: 3000 }).catch(() => {}); await wait(p, 3000); await press(p, "#sheet-close", 800); }
  const vault = p.locator("#settings .row", { hasText: "Vault" }).first();
  if (await vault.count()) { await vault.scrollIntoViewIfNeeded().catch(() => {}); await wait(p, 600); await vault.locator("button").click({ timeout: 3000 }).catch(() => {}); await wait(p, 3000); await press(p, "#sheet-close", 800); }
  await p.keyboard.press("Escape"); await wait(p, 600);
  await press(p, "#new-chat", 1800);
  await press(p, "#top-theme", 3000);                                 // the other theme
  await p.mouse.move(700, 500); await glide(p, 520); await wait(p, 1800); await glide(p, -520); await wait(p, 1500);
  await ctx.close(); await b.close();
  console.log("done");
})().catch((e) => { console.log("failed", String(e).slice(0, 400)); process.exit(1); });
