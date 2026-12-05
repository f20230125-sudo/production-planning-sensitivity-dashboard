const path = require("path");
const { chromium } = require(process.argv[2]);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 794, height: 1123 } });
  await p.emulateMedia({ media: "print" });
  await p.goto(require("url").pathToFileURL(path.resolve(__dirname, "..", "report", "Report.html")).href);
  const h = await p.evaluate(() => document.body.scrollHeight);
  const n = Math.ceil(h / 2200);
  for (let i = 0; i < n; i++) await p.screenshot({ fullPage: true, path: path.join(process.argv[3], `rep-${i}.png`), clip: { x: 0, y: i * 2200, width: 794, height: Math.min(2200, h - i * 2200) } });
  console.log("height", h, "chunks", n);
  await b.close();
})();
