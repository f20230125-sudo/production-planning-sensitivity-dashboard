// node tests/check_dashboard.cjs <playwright module dir> <out dir>
const path = require("path");
const { chromium } = require(process.argv[2]);
const out = process.argv[3];
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  await page.goto(require("url").pathToFileURL(path.resolve(__dirname, "..", "Sensitivity-Dashboard.html")).href);
  const kpi = async () => (await page.locator(".kpi .value").allInnerTexts());
  const results = {};
  results.base = await kpi();
  results.priceInfo = await page.locator("#in-price .delta").first().innerText();
  await page.screenshot({ path: path.join(out, "dash-base.png"), fullPage: true });
  for (const name of ["Carpentry +10%", "All labour +10%", "Chair profit -10", "Wood cost +25%", "No desk contract", "Desk contract 15", "Machine hours -30", "Table demand 25"]) {
    await page.getByRole("button", { name, exact: true }).click();
    results[name] = (await kpi()).slice(0, 2);
  }
  // infeasible: contract minimum far beyond capacity
  await page.getByRole("button", { name: "Base data" }).click();
  const deskMin = page.getByLabel("Desk: contract minimum", { exact: true });
  await deskMin.fill("60"); await deskMin.press("Enter"); await deskMin.blur();
  results.infeasible = await kpi();
  await page.getByRole("button", { name: "Base data" }).click();
  await page.selectOption("#sweep-param", { label: "Chair price" });
  await page.hover("#chart-z svg", { position: { x: 300, y: 120 } });
  results.tooltip = await page.locator("#chart-z .tooltip").innerText();
  await page.screenshot({ path: path.join(out, "dash-sweep.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: path.join(out, "dash-phone.png") });
  results.hscroll = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  console.log(JSON.stringify(results, null, 1));
  console.log("console errors:", errors.length ? errors : "none");
  await browser.close();
})();
