// node tests/test_js.cjs  -- compares dashboard/solver.js with the exact Python solver
const fs = require("fs");
const path = require("path");
const { solve, branchAndBound } = require(path.join(__dirname, "..", "dashboard", "solver.js"));
const cases = JSON.parse(fs.readFileSync(path.join(__dirname, "js_fixtures.json"), "utf8"));

const fails = [];
const close = (a, b) => (a === null || b === null ? a === b : Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(b)));
let nSens = 0, nInt = 0;
cases.forEach((c, k) => {
  const r = solve(c.lp);
  if (r.status !== c.status) { fails.push(`case ${k}: status ${r.status} vs ${c.status}`); return; }
  if (c.status !== "optimal") return;
  if (!close(r.z, c.z)) fails.push(`case ${k}: z ${r.z} vs ${c.z}`);
  if (c.unique) {
    nSens++;
    const s = r.sensitivity;
    c.x.forEach((v, j) => { if (!close(r.x[j], v)) fails.push(`case ${k}: x${j} ${r.x[j]} vs ${v}`); });
    c.shadow.forEach((v, i) => { if (!close(s.constraints[i].shadowPrice, v)) fails.push(`case ${k}: shadow ${i}`); });
    c.reduced.forEach((v, j) => { if (!close(s.variables[j].reducedCost, v)) fails.push(`case ${k}: reduced ${j}`); });
    c.c_range.forEach(([lo, hi], j) => {
      if (!close(s.variables[j].lower, lo) || !close(s.variables[j].upper, hi))
        fails.push(`case ${k}: c range ${j}: ${s.variables[j].lower},${s.variables[j].upper} vs ${lo},${hi}`);
    });
    c.b_range.forEach(([lo, hi], i) => {
      if (!close(s.constraints[i].lower, lo) || !close(s.constraints[i].upper, hi))
        fails.push(`case ${k}: b range ${i}: ${s.constraints[i].lower},${s.constraints[i].upper} vs ${lo},${hi}`);
    });
  }
  if ("int_z" in c) {
    nInt++;
    const bb = branchAndBound(c.lp);
    if (!close(bb.z, c.int_z)) fails.push(`case ${k}: integer z ${bb.z} vs ${c.int_z}`);
  }
});
console.log(`${cases.length} cases, ${nSens} with full sensitivity compared, ${nInt} integer plans compared`);
if (fails.length) { console.log(fails.length + " FAILURES"); fails.slice(0, 30).forEach(f => console.log("  - " + f)); process.exit(1); }
console.log("JS SOLVER MATCHES PYTHON");
