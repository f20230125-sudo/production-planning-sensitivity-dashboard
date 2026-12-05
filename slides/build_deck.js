// Builds slides/Production-Planning-Sensitivity.pptx from results/results.json
// Usage: npm install pptxgenjs && node slides/build_deck.js [optional theme script]
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const applyTheme = process.argv[2] ? require(process.argv[2]).applyTheme : async () => {};

const ROOT = path.resolve(__dirname, "..");
const R = JSON.parse(fs.readFileSync(path.join(ROOT, "results", "results.json"), "utf8"));
const B = R.base, P = R.products, INT = R.integer, ALT = R.alternatives;
const C_ = Object.fromEntries(B.constraints.map(c => [c.name, c]));
const V_ = Object.fromEntries(B.variables.map(v => [v.name, v]));
const m2 = v => v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const u = v => { const r = Math.round(v * 100) / 100; return Number.isInteger(r) ? String(r) : r.toFixed(2); };

const THEME = {
  name: "Workshop LP", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: "191919", lt1: "FFFFFF", dk2: "2B2B2B", lt2: "F2F2F2",
    accent1: "257DE0", accent2: "F47230", accent3: "00B894", accent4: "F2A600",
    accent5: "8A8A8A", accent6: "B3261E", hlink: "257DE0", folHlink: "6A4CE2" }
};
// Group members. Add Tanay's ID number in the second entry when known.
const TEAM = [["Mohammad Uzair Khan", "2023A7PS0125U"], ["Tanay Sinha", "2023A7PS0308U"]];
const TEAM_TEXT = TEAM.map(([n, i]) => i ? `${n} (${i})` : n).join(" · ");
// Who presents each slide (speaker notes start with it)
const SPEAKERS = ["Uzair", "Uzair", "Uzair", "Uzair", "Uzair", "Tanay", "Tanay", "Tanay", "Tanay", "Tanay", "Tanay", "Uzair", "Uzair"];
const HANDOVER = { 5: "(Uzair hands over: 'Tanay will now take you through the results.') ", 11: "(Tanay hands back: 'Uzair will show the dashboard.') " };
let noteNo = 0;
const speakerNote = (text) => `SPEAKER: ${SPEAKERS[noteNo]}. ${HANDOVER[noteNo++] || ""}${text}`;
const SERIES = ["257DE0", "F47230", "00B894", "F2A600"];
const GREY = "8A8A8A", LIGHT = "F2F2F2", INK2 = "555555", GRIDC = "E3E3E3";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Production Planning with a Sensitivity Analysis Dashboard";
pres.author = "Mohammad Uzair Khan and Tanay Sinha";
pres.subject = "MATH F212 Optimization, Project 26";
pres.company = "BITS Pilani, Dubai Campus";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK", background: { color: "1F1F1F" },
  objects: [],
  placeholders: [],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  objects: [{ text: { text: "MATH F212 Optimization · Project 26", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: GREY, margin: 0 } } }],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: GREY, align: "right" },
  placeholders: [],
});

function title(slide, t, sub) {
  slide.addText(t, { x: 0.6, y: 0.35, w: 12.1, h: 0.75, fontSize: 32, bold: true, color: C.text1, margin: 0, isTextBox: true, objectName: "Title" });
  if (sub) slide.addText(sub, { x: 0.6, y: 1.1, w: 12.1, h: 0.45, fontSize: 16, color: INK2, margin: 0, isTextBox: true, objectName: "Subtitle" });
}
function card(slide, x, y, w, h, name) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: LIGHT }, line: { color: LIGHT }, rectRadius: 0.08, objectName: name });
}
function stat(slide, x, y, w, big, label, color) {
  slide.addText(big, { x, y, w, h: 0.9, fontSize: 40, bold: true, color: color || C.text1, margin: 0, isTextBox: true });
  slide.addText(label, { x, y: y + 0.9, w, h: 0.6, fontSize: 14, color: INK2, margin: 0, valign: "top", isTextBox: true });
}
const chartBase = (extra) => Object.assign({
  catAxisLabelColor: "555555", valAxisLabelColor: "555555", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  legendFontFace: "+mn-lt", valGridLine: { color: GRIDC, size: 1 }, catGridLine: { style: "none" },
  dataLabelColor: "191919", dataLabelFontSize: 12, titleColor: "191919", titleFontSize: 14,
}, extra);
function bullets(slide, items, opts) {
  slide.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 8 } })),
    Object.assign({ fontSize: 16, color: C.text1, valign: "top", margin: 0.05, isTextBox: true }, opts));
}

// ------------------------------------------------------------------ 1 title
pres.addSection({ title: "Introduction" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Introduction" });
s.addText("Production Planning with a Sensitivity Analysis Dashboard", { x: 0.8, y: 2.0, w: 11.5, h: 1.6, fontSize: 40, bold: true, color: "FFFFFF", margin: 0, isTextBox: true });
s.addText("Which products should a small workshop make, what limits its profit, and what changes the answer?", { x: 0.8, y: 3.7, w: 11, h: 0.6, fontSize: 18, color: "CCCCCC", margin: 0, isTextBox: true });
s.addText("MATH F212 Optimization · Project 26 (built on Project 3) · I Semester 2026-27\n" + TEAM_TEXT, { x: 0.8, y: 5.6, w: 11, h: 0.9, fontSize: 14, color: "AAAAAA", margin: 0, isTextBox: true });
s.addNotes(speakerNote("Good morning. I'm Uzair, and with Tanay I'll present project 26, the sensitivity analysis dashboard, built on the production-planning problem, number 3. The question is simple: which products should a small workshop make each week, what limits its profit, and how does the answer change when prices, costs, resources or demand change. We wrote the simplex method ourselves, so we can show how the answer is found, not just the answer."));

// ------------------------------------------------------------------ 2 problem
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
title(s, "A workshop, four products, four scarce resources", "Illustrative data, one week, AED");
const d = R.data;
const hdr = ["", "Chair", "Table", "Bookshelf", "Desk", "Available"].map(t => ({ text: t, options: { bold: true, fill: { color: LIGHT } } }));
const rows = [hdr];
R.resources.forEach(r => rows.push([r, ...P.map(p => d.usage[r][p]), d.available[r]]));
rows.push(["Price", ...P.map(p => d.price[p]), ""]);
rows.push(["Unit profit", ...P.map(p => ({ text: u(B.unit_profit[p].value), options: { bold: true } })), ""]);
rows.push(["Market maximum", ...P.map(p => d.max_demand[p]), ""]);
rows.push(["Contract minimum", ...P.map(p => d.min_demand[p]), ""]);
s.addTable(rows, { x: 0.6, y: 1.75, w: 8.0, colW: [2.3, 1.1, 1.1, 1.3, 1.1, 1.1], fontSize: 14, color: "191919", border: { type: "solid", color: GRIDC, pt: 1 }, align: "center", rowH: 0.42 });
card(s, 9.0, 1.75, 3.75, 4.6, "Question card");
s.addText([
  { text: "Decide", options: { bold: true, fontSize: 18, breakLine: true } },
  { text: "units of each product per week", options: { fontSize: 15, breakLine: true } },
  { text: " ", options: { fontSize: 10, breakLine: true } },
  { text: "To", options: { bold: true, fontSize: 18, breakLine: true } },
  { text: "maximise profit = price − resource cost", options: { fontSize: 15, breakLine: true } },
  { text: " ", options: { fontSize: 10, breakLine: true } },
  { text: "Subject to", options: { bold: true, fontSize: 18, breakLine: true } },
  { text: "resources, market limits, and two signed contracts: ≥ 10 tables (hotel), ≥ 5 desks (school)", options: { fontSize: 15 } },
], { x: 9.25, y: 1.95, w: 3.3, h: 4.2, color: C.text1, valign: "top", margin: 0, isTextBox: true });
s.addNotes(speakerNote("The workshop makes chairs, tables, bookshelves and desks. Each uses carpentry time, finishing time, wood and machine time in different amounts. Unit profit is price minus the cost of the resources used, so I can change prices and resource costs separately. The desk has the highest unit profit, 265 dirhams. There are market limits, and two contracts: at least 10 tables and at least 5 desks. Those two minimums matter later, because they force a Phase I in the simplex."));

// ------------------------------------------------------------------ 3 formulation
pres.addSection({ title: "Model and method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Model and method" });
title(s, "The linear program: 4 variables, 10 constraints");
const lin = a => a.map((v, j) => v === "0" ? null : (v === "1" ? "" : v) + "x" + (j + 1)).filter(Boolean).join(" + ");
const REL = { "<=": "≤", ">=": "≥", "=": "=" };
const formRuns = [{ text: "max  Z = " + lin(R.lp.c), options: { bold: true, breakLine: true } }, { text: "subject to", options: { breakLine: true, color: INK2 } }];
R.lp.A.forEach((a, i) => formRuns.push({ text: `${lin(a)}  ${REL[R.lp.senses[i]]}  ${R.lp.b[i]}`, options: { breakLine: true } }));
formRuns.push({ text: "x1, x2, x3, x4 ≥ 0" });
card(s, 0.6, 1.5, 6.6, 5.2, "Formulation card");
s.addText(formRuns, { x: 0.85, y: 1.65, w: 6.2, h: 4.9, fontSize: 15, fontFace: "Courier New", color: C.text1, valign: "top", margin: 0, isTextBox: true, paraSpaceAfter: 2 });
const legend = [["x1 … x4", "chairs, tables, bookshelves, desks made per week"], ["Rows 1-4", "carpentry, finishing, wood, machine time"], ["Rows 5-8", "market maximum for each product"], ["Rows 9-10", "contracts: tables ≥ 10, desks ≥ 5"], ["Standard form", "8 slacks, 2 surpluses, 2 artificials: 16 columns"]];
legend.forEach(([k, v], i) => {
  s.addText([{ text: k, options: { bold: true, breakLine: true } }, { text: v, options: { color: INK2 } }], { x: 7.6, y: 1.55 + i * 1.0, w: 5.1, h: 0.9, fontSize: 15, valign: "top", margin: 0, isTextBox: true });
});
s.addNotes(speakerNote("Here is the full model. Four decision variables, the number of each product. The objective is 74 x1 plus 190 x2 plus 133 x3 plus 265 x4. Four resource rows, four market rows, and the two contract rows, which are greater-than-or-equal. In standard form that gives 8 slack variables, 2 surplus variables and 2 artificial variables, so 16 columns."));

// ------------------------------------------------------------------ 4 method
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Model and method" });
title(s, "Everything is computed by code written for this project", "Python with exact fractions; no optimisation library inside the solver");
const methods = [
  ["Two-phase simplex", "Phase I removes the artificials; Phase II maximises profit. Dantzig entering rule, minimum ratio test, Bland's rule after a degenerate pivot."],
  ["Sensitivity analysis", "From the optimal basis: shadow prices y = cB·B⁻¹, reduced costs, ranges for profits and for right-hand sides."],
  ["Duality", "The dual is built automatically and solved separately: same optimum, same prices."],
  ["Branch and bound", "Whole-number plan: branch on the most fractional product, prune by the LP bound."],
];
methods.forEach(([h, t], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.8 + Math.floor(i / 2) * 2.05;
  card(s, x, y, 5.9, 1.8, "Method " + (i + 1));
  s.addText([{ text: h, options: { bold: true, fontSize: 18, breakLine: true } }, { text: t, options: { fontSize: 14, color: INK2 } }], { x: x + 0.25, y: y + 0.15, w: 5.4, h: 1.5, valign: "top", margin: 0, isTextBox: true });
});
s.addText([{ text: "Checked: ", options: { bold: true } }, { text: "600 random LPs against brute-force corner points · Taha's Reddy Mikks textbook values · 300/300 random LPs and the full model against SciPy HiGHS in Colab · JavaScript dashboard solver matches Python on 501 LPs" }],
  { x: 0.6, y: 6.0, w: 12.1, h: 0.75, fontSize: 14, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("We did not call a library to solve the LP. The solver is a two-phase simplex in Python with exact fractions, so a tableau shows 1160 over 23, not 50.43478. From the final basis it computes shadow prices, reduced costs and ranges. It also builds and solves the dual, and does branch and bound for whole units. To trust it, we tested it on 600 random LPs against brute-force enumeration of corner points, on the textbook Reddy Mikks example, and in Colab against SciPy's HiGHS solver: all agree."));

// ------------------------------------------------------------------ 5 simplex path
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Model and method" });
title(s, "Seven pivots: two to meet the contracts, five to raise profit");
const piv = [];
R.steps.forEach((st, i) => { if (st.entering && st.leaving) { const nx = R.steps[i + 1]; piv.push({ phase: st.phase, ent: st.entering, lev: st.leaving, pv: st.pivot_value, obj: nx.zrow[nx.zrow.length - 1] }); } });
const ev = s => { const [a, b] = s.split("/"); return b ? +a / +b : +a; };
const p2 = piv.filter(p => p.phase === 2);
const start2 = R.steps.find(st => st.phase === 2).zrow.slice(-1)[0];
s.addChart(pres.charts.BAR, [{ name: "Profit", labels: ["start", ...p2.map((p, i) => `pivot ${i + 1}: ${p.ent} in`)], values: [ev(start2), ...p2.map(p => ev(p.obj))] }],
  chartBase({ x: 0.6, y: 1.5, w: 7.6, h: 5.2, barDir: "col", chartColors: ["257DE0"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", valAxisLabelFormatCode: "#,##0", showLegend: false, showTitle: true, title: "Phase II: profit after each pivot (AED)", valAxisMinVal: 0, catAxisLabelFontSize: 11 }));
const tr = [[{ text: "Phase", options: { bold: true, fill: { color: LIGHT } } }, { text: "Enters", options: { bold: true, fill: { color: LIGHT } } }, { text: "Leaves", options: { bold: true, fill: { color: LIGHT } } }, { text: "Pivot", options: { bold: true, fill: { color: LIGHT } } }]];
piv.forEach(p => tr.push([String(p.phase), p.ent, p.lev, p.pv]));
s.addTable(tr, { x: 8.6, y: 1.6, w: 4.1, colW: [0.8, 1.2, 1.0, 1.1], fontSize: 14, color: "191919", border: { type: "solid", color: GRIDC, pt: 1 }, align: "center", rowH: 0.42 });
s.addText("Phase I brings Table and Desk into the basis so the contracts hold (artificials 15 → 5 → 0). Full tableaus with row operations are in Appendix A of the report.", { x: 8.6, y: 5.2, w: 4.1, h: 1.4, fontSize: 14, color: INK2, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("This is the simplex path for the base model. One solve with sensitivity takes about 2.5 milliseconds in Python and 0.03 in the browser. Phase I needs two pivots: Table and Desk enter so the two contracts are satisfied, and the sum of the artificials goes from 15 to 5 to 0. Phase II starts at 3,225 dirhams, the contract-only plan, and five pivots take it to 14,239.13. The report's appendix shows every tableau, the ratio test and the row operations."));

// ------------------------------------------------------------------ 6 optimal plan
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
title(s, "Optimal plan: AED 14,239 a week, or 14,228 in whole units");
s.addChart(pres.charts.BAR, [
  { name: "LP optimum", labels: P, values: P.map(p => Math.round(B.x[p].value * 100) / 100) },
  { name: "Whole units (branch and bound)", labels: P, values: P.map(p => INT.x[p].value) }],
  chartBase({ x: 0.6, y: 1.5, w: 7.4, h: 5.2, barDir: "col", chartColors: ["257DE0", "B3B3B3"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "General", showLegend: true, legendPos: "b", legendFontSize: 12, showTitle: true, title: "Units per week", valAxisMinVal: 0, barGapWidthPct: 60 }));
stat(s, 8.5, 1.6, 4.3, "AED " + m2(B.z.value), "LP optimum: 1160/23 chairs, 730/23 tables, 545/23 bookshelves, 5 desks");
stat(s, 8.5, 3.35, 4.3, "AED " + m2(INT.z.value), `whole units (${P.map(p => u(INT.x[p].value)).join(", ")}), only ${m2(B.z.value - INT.z.value)} below the LP bound`);
stat(s, 8.5, 5.1, 4.3, String(INT.nodes), "LP relaxations solved by branch and bound");
s.addNotes(speakerNote("The LP optimum is 50.43 chairs, 31.74 tables, 23.70 bookshelves and 5 desks, for 14,239.13 dirhams a week. We cannot sell part of a chair, so branch and bound finds the best whole-number plan: 56 chairs, 30 tables, 23 bookshelves, 5 desks, worth 14,228, just 11 dirhams below the LP bound. Notice the desk: highest unit profit, but only the 5 the contract requires."));

// ------------------------------------------------------------------ 7 bottlenecks
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
const carp = C_["Carpentry hours"];
title(s, `Carpentry is the bottleneck: one more hour is worth AED ${m2(carp.shadow_price.value)}`);
const res4 = R.resources;
s.addChart(pres.charts.BAR, [{ name: "Shadow price", labels: res4.map(r => r.replace(" (board-ft)", " (per bd-ft)")), values: res4.map(r => C_[r].shadow_price.value) }],
  chartBase({ x: 0.6, y: 1.5, w: 6.8, h: 4.0, barDir: "bar", chartColors: ["257DE0"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", showLegend: false, showTitle: true, title: "Shadow price: extra profit per extra unit of resource (AED)", valAxisMinVal: 0, valAxisMaxVal: 45, catAxisOrientation: "maxMin" }));
s.addText(res4.map((r, i) => ({ text: `${r}: ${u(C_[r].lhs.value)} of ${u(C_[r].rhs.value)} used · price valid ${u(C_[r].lower.value)} to ${C_[r].upper ? u(C_[r].upper.value) : "∞"}`, options: { breakLine: i < 3, paraSpaceAfter: 4 } })),
  { x: 0.6, y: 5.6, w: 6.8, h: 1.2, fontSize: 13, color: INK2, margin: 0, valign: "top", isTextBox: true });
const insights = [
  ["Overtime pays up to AED " + m2(30 + carp.shadow_price.value) + "/h", `Carpentry is already costed at 30/h, so its shadow price is extra margin. Valid from ${u(carp.lower.value)} to ${u(carp.upper.value)} h.`],
  [`Machine time: ${u(C_["Machine hours"].slack.value)} h idle`, "Shadow price 0. More machine time, or more marketing (no market limit binds), adds nothing."],
  [`Desk contract costs AED ${m2(-C_["Contract Desk"].shadow_price.value)} per desk`, "Shadow price of the ≥ 5 row is negative: each required desk lowers profit."],
];
insights.forEach(([h, t], i) => {
  card(s, 7.8, 1.5 + i * 1.75, 4.95, 1.55, "Insight " + (i + 1));
  s.addText([{ text: h, options: { bold: true, fontSize: 17, breakLine: true } }, { text: t, options: { fontSize: 14, color: INK2 } }], { x: 8.0, y: 1.6 + i * 1.75, w: 4.6, h: 1.4, valign: "top", margin: 0, isTextBox: true });
});
s.addNotes(speakerNote("The shadow prices say what limits profit. Carpentry, finishing and wood are all used up, but carpentry is worth by far the most: 37.83 dirhams per extra hour, valid between 217.5 and 303.75 hours. Because carpentry is already costed at 30 an hour, overtime is worth buying up to about 67.83 an hour. Machine time has 47.5 idle hours, so its price is zero; no market limit is binding either. The school contract has a negative shadow price: every desk it requires costs 16.52 dirhams of profit. We checked these against the dual, solved separately: same optimum, same prices, complementary slackness holds."));

// ------------------------------------------------------------------ 8 desk paradox
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
title(s, "Desk paradox: best profit per unit, worst per carpentry hour");
const perH = P.map(p => B.unit_profit[p].value / ev(d.usage["Carpentry hours"][p]));
s.addChart(pres.charts.BAR, [{ name: "per unit", labels: P, values: P.map(p => B.unit_profit[p].value) }],
  chartBase({ x: 0.6, y: 1.5, w: 5.9, h: 4.3, barDir: "col", chartColors: ["B3B3B3", "B3B3B3", "B3B3B3", "F2A600"], invertedColors: ["B3B3B3"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", showLegend: false, showTitle: true, title: "Profit per unit (AED)", valAxisMinVal: 0, valAxisMaxVal: 300 }));
s.addChart(pres.charts.BAR, [{ name: "per carpentry hour", labels: P, values: perH }],
  chartBase({ x: 6.85, y: 1.5, w: 5.9, h: 4.3, barDir: "col", chartColors: ["B3B3B3", "B3B3B3", "B3B3B3", "F2A600"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", showLegend: false, showTitle: true, title: "Profit per carpentry hour (AED)", valAxisMinVal: 0, valAxisMaxVal: 80 }));
s.addText(`Desks enter the plan only if their unit profit rises above AED ${m2(V_.Desk.upper.value)} (price above AED ${m2(R.scenarios.find(x => x.label.startsWith("Desk price")).break_even_price.value)}). Even per-hour ranking is not enough: three resources bind at once, and only the LP weighs them together.`,
  { x: 0.6, y: 6.0, w: 12.1, h: 0.8, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("Why so few desks? Per unit the desk earns the most, 265. But it needs 6 carpentry hours, so per carpentry hour it earns the least, 44 dirhams. The bookshelf earns 66.5 per carpentry hour. The objective range says the desk's unit profit would have to rise above 281.52, a price above 696.52, before more desks pay. Ranking by profit per hour is better than by profit per unit, but with three binding resources only the LP gets the trade-off right."));

// ------------------------------------------------------------------ 9 what-if labour
pres.addSection({ title: "What-if analysis" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What-if analysis" });
const s1 = R.scenarios[0];
title(s, `Labour +10%: +AED ${m2(s1.dz.value)} vs ${m2(s1.shadow_prediction.value)} predicted`);
const sw = R.sweeps.carpentry.filter(p => p.status === "optimal");
s.addChart(pres.charts.LINE, [{ name: "Optimal profit", labels: sw.map(p => String(p.value)), values: sw.map(p => p.z) }],
  chartBase({ x: 0.6, y: 1.5, w: 7.6, h: 5.2, chartColors: ["257DE0"], lineSize: 2, lineDataSymbol: "none", showLegend: false, showTitle: true, title: "Optimal profit (AED) vs carpentry hours available", valAxisMinVal: 8000, valAxisLabelFormatCode: "#,##0", catAxisLabelFrequency: 10, catAxisLabelFontSize: 11 }));
const segs = R.segments.carpentry;
const segRows = [[{ text: "Carpentry hours", options: { bold: true, fill: { color: LIGHT } } }, { text: "AED per extra hour", options: { bold: true, fill: { color: LIGHT } } }]];
segs.forEach(g => segRows.push([`${u(g.from.value)} – ${u(g.to.value)}`, { text: m2(g.shadow_price.value), options: { bold: g.from.value <= 280 && g.to.value >= 280 } }]));
s.addTable(segRows, { x: 8.6, y: 1.6, w: 4.1, colW: [2.1, 2.0], fontSize: 14, color: "191919", border: { type: "solid", color: GRIDC, pt: 1 }, align: "center", rowH: 0.4 });
s.addText(`280 → 308 h. Prediction: 28 × ${m2(carp.shadow_price.value)} = ${m2(s1.shadow_prediction.value)}. Actual: ${m2(s1.dz.value)}, because 308 h is past ${u(carp.upper.value)} h, where the basis changes. All labour (carpentry and finishing) +10%: +${m2(R.scenarios[2].dz.value)}; finishing alone only +${m2(R.scenarios[1].dz.value)}.`,
  { x: 8.6, y: 4.6, w: 4.1, h: 2.2, fontSize: 14, color: INK2, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("The professor's first example question: what if labour increases by 10 percent? Carpentry goes from 280 to 308 hours and profit rises by 1,049.67. The shadow price predicted 1,059.13. The difference is the lesson: a shadow price is only valid inside its range, which ends at 303.75 hours. After that, wood stops being binding and the table market limit becomes binding, and each extra hour is worth only 35.60. The curve is piecewise linear and concave; the table on the right lists each piece exactly. And since the workshop has two kinds of labour: raising both carpentry and finishing by 10 percent adds 1,142.42, while finishing alone adds only 87.59. Extra hours pay only at the bottleneck."));

// ------------------------------------------------------------------ 10 scenarios
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What-if analysis" });
title(s, "Each what-if re-solves the whole model");
const scRows = [["Scenario", "Chair", "Table", "Bookshelf", "Desk", "Profit", "Change"].map(t => ({ text: t, options: { bold: true, fill: { color: LIGHT } } }))];
R.scenarios.forEach(x => scRows.push([x.label.replace(" (profit 74 -> 64)", "").replace(" (carpentry 308 h, finishing 220 h)", " (both pools)").replace(" AED per board-ft", "").replace(/->/g, "→"), ...P.map(p => u(x.x[p].value)), m2(x.z.value), { text: (x.dz.value > 0 ? "+" : "") + m2(x.dz.value), options: { color: x.dz.value < -0.005 ? "B3261E" : x.dz.value > 0.005 ? "0A7A2A" : "191919", bold: true } }]));
scRows.splice(1, 0, ["Base data", ...P.map(p => u(B.x[p].value)), m2(B.z.value), "–"]);
s.addTable(scRows, { x: 0.6, y: 1.5, w: 12.1, colW: [4.1, 1.1, 1.1, 1.3, 1.1, 1.7, 1.7], fontSize: 13, color: "191919", border: { type: "solid", color: GRIDC, pt: 1 }, align: "center", rowH: 0.36 });
s.addText(`Chair profit falls 74 → 64: outside its narrow range (${m2(V_.Chair.lower.value)} to ${m2(V_.Chair.upper.value)}), so chairs drop out and desks return. Desk contract 15: inside its range, so the change is exactly 10 × −${m2(-C_["Contract Desk"].shadow_price.value)}.`,
  { x: 0.6, y: 5.95, w: 12.1, h: 0.8, fontSize: 15, color: C.text1, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("Here are more what-ifs. The second example question: what if Product A's profit decreases? A 10-dirham cut in the chair price is outside the chair's narrow range of 72.23 to 76, so the mix changes completely: no chairs, 40 tables, and desks come back. Wood cost up 25 percent costs about 2,092. The table also has the finishing-only and all-labour versions of the 10 percent question. Removing the desk contract gains exactly 5 times 16.52, and raising it to 15 costs exactly 10 times 16.52, because 15 is still inside the range. Losing 30 machine hours changes nothing, as the slack predicted."));

// ------------------------------------------------------------------ 11 comparison
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "What-if analysis" });
const gu = ALT["Greedy: highest profit per unit first"];
title(s, `Simple rules lose up to ${gu.gap_vs_integer_pct.toFixed(1)}% of weekly profit`);
const order = ["Branch and bound (whole units)", "LP optimum rounded down", "Same share of every demand cap", "Greedy: highest profit margin (%) first", "Greedy: highest profit per unit first"];
const lbl = { "Branch and bound (whole units)": "Optimal whole-unit plan", "LP optimum rounded down": "LP answer rounded down", "Same share of every demand cap": "Same share of every market limit", "Greedy: highest profit margin (%) first": "Highest margin % first", "Greedy: highest profit per unit first": "Highest unit profit first" };
s.addChart(pres.charts.BAR, [{ name: "Profit", labels: order.map(k => lbl[k]), values: order.map(k => ALT[k].profit.value) }],
  chartBase({ x: 0.6, y: 1.5, w: 7.8, h: 5.2, barDir: "bar", chartColors: ["257DE0", "B3B3B3", "B3B3B3", "B3B3B3", "B3B3B3"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", showLegend: false, showTitle: true, title: "Weekly profit (AED); axis starts at 11,000", valAxisMinVal: 11000, valAxisMaxVal: 15000, catAxisOrientation: "maxMin", valAxisLabelFormatCode: "#,##0" }));
const gaps = order.slice(1).map(k => [lbl[k], ALT[k].gap_vs_integer_pct.toFixed(2) + "%", m2(INT.z.value - ALT[k].profit.value)]);
const gRows = [["Rule", "Gap", "AED / week"].map(t => ({ text: t, options: { bold: true, fill: { color: LIGHT } } })), ...gaps];
s.addTable(gRows, { x: 8.8, y: 1.6, w: 3.95, colW: [1.95, 0.9, 1.1], fontSize: 13, color: "191919", border: { type: "solid", color: GRIDC, pt: 1 }, align: "center", rowH: 0.5 });
s.addText("Rules ignore which resource is scarce. Rounding the LP down leaves capacity idle; branch and bound finds a different mix (56 chairs, 30 tables).",
  { x: 8.8, y: 4.9, w: 3.95, h: 1.7, fontSize: 14, color: INK2, margin: 0, valign: "top", isTextBox: true });
s.addNotes(speakerNote("Is optimisation worth it? We compared the optimal plan with rules a planner might use. Making the highest-profit product first fills carpentry with desks and earns 12,500, 12.15 percent less, about 1,728 dirhams a week. Ranking by margin or making the same share of every product is better but still loses 7 to 9 percent. Even rounding the LP answer down loses 1.79 percent; branch and bound finds a different mix that uses the capacity better."));

// ------------------------------------------------------------------ 12 dashboard
pres.addSection({ title: "Dashboard and conclusion" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Dashboard and conclusion" });
title(s, "The dashboard: change any input, see the new optimum instantly");
s.addImage({ path: path.join(ROOT, "report", "dashboard.png"), x: 0.6, y: 1.45, w: 7.6, h: 5.81 * 7.6 / 7.6 * (1100 / 1440), altText: "Dashboard screenshot", objectName: "Dashboard screenshot" });
bullets(s, [
  "One HTML file, works offline in any browser",
  "Sliders for product price (sets product profit), resource availability, resource cost, market limits and contracts",
  "Shows plan, whole-unit plan, bottleneck, shadow prices, ranges and reduced costs",
  "Sweeps any parameter and plots profit and mix",
  "Compares the optimum with simple rules",
  "Same algorithm ported to JavaScript; matches the Python solver on 501 LPs",
], { x: 8.6, y: 1.55, w: 4.15, h: 5.2, fontSize: 15 });
s.addNotes(speakerNote("This is the dashboard, which is what project 26 asks for. It is a single HTML file and runs offline. Every slider change re-solves the LP in the browser with a JavaScript port of our simplex, so you can combine changes, which a one-at-a-time range cannot do. I'll show it live now: for example, the carpentry plus 10 percent preset, and the chair price sweep."));

// ------------------------------------------------------------------ 13 limits + conclusion
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Dashboard and conclusion" });
s.addText("What the model tells the workshop", { x: 0.8, y: 0.6, w: 11.7, h: 0.8, fontSize: 32, bold: true, color: "FFFFFF", margin: 0, isTextBox: true });
const concl = [
  ["Buy carpentry overtime", "up to about AED 67.83/h; machine time and marketing add nothing"],
  ["Price the desk contract", "it costs AED 16.52 per required desk"],
  ["Watch the chair price", "the plan changes outside 72.23–76.00 unit profit"],
];
concl.forEach(([h, t], i) => {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.8 + i * 3.95, y: 1.7, w: 3.7, h: 1.6, fill: { color: "2E2E2E" }, line: { color: "2E2E2E" }, rectRadius: 0.08, objectName: "Conclusion " + (i + 1) });
  s.addText([{ text: h, options: { bold: true, fontSize: 19, color: "FFFFFF", breakLine: true } }, { text: t, options: { fontSize: 15, color: "CCCCCC" } }], { x: 1.05 + i * 3.95, y: 1.9, w: 3.25, h: 1.3, valign: "top", margin: 0, isTextBox: true });
});
s.addText("Limitations", { x: 0.8, y: 3.8, w: 6, h: 0.5, fontSize: 20, bold: true, color: "FFFFFF", margin: 0, isTextBox: true });
s.addText([
  "Linear costs (no bulk discounts, no overtime premium in the model)",
  "Fixed, certain data; ranges are one input at a time",
  "One week, no inventory or set-ups; illustrative numbers",
].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1, paraSpaceAfter: 6 } })), { x: 0.8, y: 4.35, w: 11.5, h: 1.6, fontSize: 16, color: "DDDDDD", margin: 0.05, valign: "top", isTextBox: true });
s.addText("Thank you · Questions?", { x: 0.8, y: 6.5, w: 11.5, h: 0.5, fontSize: 18, color: "AAAAAA", margin: 0, isTextBox: true });
s.addNotes(speakerNote("To conclude: the LP gives a plan, but its real value is the information around the plan. Buy carpentry overtime up to about 67.83 an hour. The desk contract costs 16.52 per desk, so price it accordingly. And the chair price is where the plan is most sensitive. Limitations: costs are assumed linear, the data are certain and illustrative, ranges are one change at a time, and it is a single week. Thank you; Tanay and I are happy to take questions."));

(async () => {
  const out = path.join(__dirname, "Production-Planning-Sensitivity.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
