// node tests/shot_dashboard.cjs <playwright module dir>  -> report/dashboard.png
const path = require("path");
const { chromium } = require(process.argv[2]);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 1100 }, deviceScaleFactor: 1.5 });
  await p.goto(require("url").pathToFileURL(path.resolve(__dirname, "..", "Sensitivity-Dashboard.html")).href);
  await p.screenshot({ path: path.resolve(__dirname, "..", "report", "dashboard.png"), clip: { x: 0, y: 0, width: 1440, height: 1100 } });
  await b.close();
})();
