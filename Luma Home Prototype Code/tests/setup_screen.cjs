// Walks the setup screen in a real browser: tests/test_setup_screen.py starts a real Luma and hands this its address.
// Prints one JSON report. Screenshots go to the folder given, for a person to look at.
const { chromium } = require("playwright");
const [, , url, out, sizes] = process.argv;
(async () => {
  const browser = await chromium.launch();
  const report = { errors: [], sizes: {} };
  for (const size of (sizes || "1280x820,390x780").split(",")) {
    const [width, height] = size.split("x").map(Number);
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    const r = report.sizes[size] = { steps: [] };
    page.on("console", (m) => { if (m.type() === "error" && !/favicon|Failed to load resource/.test(m.text())) report.errors.push(size + ": " + m.text()); });
    page.on("pageerror", (e) => report.errors.push(size + ": " + e.message));
    await page.goto(url, { waitUntil: "networkidle" });
    const check = async (name) => {
      await page.waitForTimeout(450);
      const seen = await page.evaluate(() => {
        const lsu = document.querySelector(".lsu");
        if (!lsu) return { open: false };
        const wide = [...lsu.querySelectorAll("*")].filter((e) => { const b = e.getBoundingClientRect(); return b.width && (b.right > innerWidth + 1 || b.left < -1); }).map((e) => e.className || e.tagName).slice(0, 5);
        const small = [...lsu.querySelectorAll("button")].filter((b) => { const q = b.getBoundingClientRect(); return q.width && (q.height < 36 || q.width < 36); }).map((b) => b.textContent.trim()).slice(0, 5);
        const unnamed = [...lsu.querySelectorAll("button, input")].filter((b) => !(b.textContent.trim() || b.getAttribute("aria-label") || b.placeholder)).length;
        return { open: true, wide, small, unnamed, text: lsu.innerText, buttons: [...lsu.querySelectorAll("button")].filter((b) => b.getBoundingClientRect().width).map((b) => b.textContent.trim()) };
      });
      r.steps.push({ name, ...seen });
      if (out) await page.screenshot({ path: `${out}/${size}-${name}.png` });
      return seen;
    };
    const tap = (label) => page.locator(".lsu button", { hasText: label }).first().click();
    await page.waitForSelector(".lsu", { timeout: 8000 });
    await check("1-hello");
    if (await page.locator(".lsu-ask input").count()) { await page.fill(".lsu-ask input", "Sam"); }
    await tap("Continue");
    await check("2-try");
    await tap("Leave a note on my Desktop");
    await page.waitForSelector(".lsu-file");
    await check("3-tried");
    await tap("Continue");
    await check("4-computer");
    await page.locator(".lsu-item", { hasText: "Open apps" }).locator("button").click();
    await page.locator(".lsu-item", { hasText: "Look in my folders" }).locator("button").click();
    if (await page.locator(".lsu-item", { hasText: "right away" }).locator("button", { hasText: "Allow" }).count()) {
      await page.locator(".lsu-item", { hasText: "right away" }).locator("button", { hasText: "Allow" }).click();
      await check("5-waiting-for-macos");
      await page.waitForSelector(".lsu-item.is-done:has-text('right away')", { timeout: 9000 }).catch(() => {});
    }
    await check("6-computer-done");
    await tap("Continue");
    await check("7-connect");
    await tap("Finish");
    await check("8-done");
    await tap("Go to Home");
    await page.waitForTimeout(700);
    r.closed = !(await page.locator(".lsu").count());
    r.card = await page.locator(".lsu-start").count() ? await page.locator(".lsu-start").innerText() : null;
    if (out) await page.screenshot({ path: `${out}/${size}-9-home.png` });
    // opened again from Getting started, it starts at the next thing and never at hello
    if (r.card) { await page.locator(".lsu-start .lsu-start-go").click(); await page.waitForSelector(".lsu"); r.again = (await check("10-again")).text.slice(0, 200); }
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForTimeout(900);
    r.reopened = Boolean(await page.locator(".lsu").count());
    await page.close();
  }
  await browser.close();
  console.log(JSON.stringify(report));
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
