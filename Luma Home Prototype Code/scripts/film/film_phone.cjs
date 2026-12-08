const { chromium } = require("playwright");
const out = process.argv[2], base = "http://127.0.0.1:8791";
const wait = (p, ms) => p.waitForTimeout(ms);
const glide = async (p, dy) => { await p.evaluate((y) => window.scrollBy({ top: y, behavior: "smooth" }), dy); await wait(p, 1500); };
async function tap(p, sel, after = 2200) { const el = p.locator(sel).first(); if (await el.count() && await el.isVisible()) { await el.scrollIntoViewIfNeeded().catch(() => {}); await wait(p, 500); await el.tap({ timeout: 4000, force: true }).catch(() => {}); await wait(p, after); return true; } return false; }
async function say(p, text, after = 3000) {
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await wait(p, 900);
  const box = p.locator("#ask-text"); await box.tap({ force: true, timeout: 5000 }).catch(() => {}); await box.focus(); await box.pressSequentially(text, { delay: 42 }); await wait(p, 400);
  await p.keyboard.press("Enter"); await wait(p, after);
}
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: "dark",
                                   recordVideo: { dir: out, size: { width: 780, height: 1688 } } });
  const p = await ctx.newPage();
  await p.goto(base + "/phone/", { waitUntil: "networkidle" }); await wait(p, 2500);
  for (let i = 0; i < 6; i++) {                                         // the tour, a slide at a time
    const next = p.locator("#tour-next"); if (!(await next.count()) || !(await next.isVisible())) break;
    await wait(p, 1500); await next.tap().catch(() => {}); await wait(p, 600);
  }
  await tap(p, "#tour-skip", 800);
  await wait(p, 2500);                                                  // Luma on its stage
  await say(p, "set an alarm for 7 am", 3200);                            // the reply opens as a chat
  const reply = async (text, after = 3000) => { const box = p.locator('#sheet-body input[placeholder="Reply to Luma"]').first();
    if (!(await box.count())) return; await box.focus(); await box.pressSequentially(text, { delay: 42 }); await wait(p, 400); await p.keyboard.press("Enter"); await wait(p, after); };
  await reply("add coffee to my shopping list");
  await reply("remind me to call mom at six thirty");
  await reply("what's 18% of 240", 3200);
  await tap(p, "#sheet-close", 1200);
  await glide(p, 420); await glide(p, 420);                             // today's chats, memory
  await tap(p, "#deck-next", 1100); await tap(p, "#deck-next", 1300);
  await glide(p, 420); await glide(p, 380);                             // how to be with you, your Luma
  await tap(p, "#house", 3200); await tap(p, "#sheet-close", 900);       // Home: connect once
  await tap(p, "#fold summary", 1800);                                  // More
  await glide(p, 300);
  await tap(p, "#vault", 3200); await tap(p, "#sheet-close", 900);
  await tap(p, "#nap", 3000);                                           // a nap
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await wait(p, 3000);
  await glide(p, 520); await tap(p, "#nap", 1500);                      // and awake again
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await wait(p, 1200);
  await tap(p, "#chain-list > *", 3200); await tap(p, "#sheet-close", 900);
  await p.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await wait(p, 2500);
  await ctx.close(); await b.close();
  console.log("done");
})().catch((e) => { console.log("failed", String(e).slice(0, 400)); process.exit(1); });
