const { chromium } = require("playwright");
const [out, kind] = process.argv.slice(2), base = "http://127.0.0.1:8802";
async function read(p, speed) {
  await p.waitForTimeout(1800);
  await p.evaluate(async (pxPerSec) => {
    document.documentElement.style.scrollBehavior = "auto";
    const end = document.documentElement.scrollHeight - innerHeight, t0 = performance.now(), dur = Math.max(1, end / pxPerSec * 1000);
    await new Promise((done) => { const step = (t) => { const k = Math.min(1, (t - t0) / dur); scrollTo(0, end * k); k < 1 ? requestAnimationFrame(step) : done(); }; requestAnimationFrame(step); });
  }, speed);
  await p.waitForTimeout(1000);
}
(async () => {
  const b = await chromium.launch();
  const phone = kind === "phone";
  const ctx = await b.newContext(phone
    ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, recordVideo: { dir: out, size: { width: 780, height: 1688 } } }
    : { viewport: { width: 1440, height: 900 }, recordVideo: { dir: out, size: { width: 1440, height: 900 } } });
  const p = await ctx.newPage();
  for (const path of ["/", "/luma", "/luma-desktop.html", "/product.html", "/faq.html"]) {
    await p.goto(base + path, { waitUntil: "load" });
    await read(p, phone ? 760 : 680);
  }
  await ctx.close(); await b.close(); console.log("done");
})().catch((e) => { console.log("failed", String(e).slice(0, 300)); process.exit(1); });
