/*
 * Two-phase simplex, sensitivity analysis and branch and bound in plain JavaScript.
 * A floating-point port of solver/lp.py (same rules: Dantzig entering column,
 * Bland's rule after a degenerate pivot, minimum-ratio leaving row with ties to the
 * smallest basic index). Tested against the Python solver by tests/test_js.mjs.
 */
(function (root) {
  "use strict";
  const EPS = 1e-9;

  function solve(lp, opts) {
    opts = opts || {};
    const m = lp.A.length, n = lp.c.length;
    const sign = [], senses = [], b = [], rows = [];
    for (let i = 0; i < m; i++) {
      let a = lp.A[i].slice(), s = lp.senses[i], bi = lp.b[i];
      if (bi < 0) {
        a = a.map(v => -v); bi = -bi;
        s = s === "<=" ? ">=" : s === ">=" ? "<=" : "=";
        sign.push(-1);
      } else sign.push(1);
      rows.push(a); senses.push(s); b.push(bi);
    }
    const names = (lp.varNames || lp.c.map((_, j) => "x" + (j + 1))).slice();
    const kind = new Array(n).fill("x");
    const extra = [];
    senses.forEach((s, i) => {
      if (s === "<=") extra.push([i, 1, "s" + (i + 1), "slack"]);
      else if (s === ">=") extra.push([i, -1, "e" + (i + 1), "surplus"]);
    });
    senses.forEach((s, i) => { if (s !== "<=") extra.push([i, 1, "a" + (i + 1), "art"]); });
    extra.forEach(e => { names.push(e[2]); kind.push(e[3]); });
    const N = names.length;
    const T = rows.map((r, i) => r.concat(new Array(N - n).fill(0), [b[i]]));
    const basis = new Array(m);
    extra.forEach((e, k) => {
      T[e[0]][n + k] = e[1];
      if (e[3] === "slack" || e[3] === "art") basis[e[0]] = n + k;
    });
    const A0 = T.map(r => r.slice(0, N));
    const log = [];
    let pivots = 0;

    function zrow(cost) {
      const z = [];
      for (let j = 0; j <= N; j++) {
        let s = 0;
        for (let i = 0; i < T.length; i++) s += cost[basis[i]] * T[i][j];
        z.push(j < N ? s - cost[j] : s);
      }
      return z;
    }
    function pivot(z, r, k) {
      const p = T[r][k];
      for (let j = 0; j <= N; j++) T[r][j] /= p;
      for (let i = 0; i < T.length; i++) {
        if (i === r) continue;
        const f = T[i][k];
        if (Math.abs(f) > 0) for (let j = 0; j <= N; j++) T[i][j] -= f * T[r][j];
        T[i][k] = i === r ? 1 : 0;
      }
      const f = z[k];
      if (Math.abs(f) > 0) for (let j = 0; j <= N; j++) z[j] -= f * T[r][j];
      z[k] = 0;
    }
    function runPhase(phase, z, cols) {
      let degLast = false;
      for (let it = 0; it < 1000; it++) {
        const inB = new Set(basis);
        const cand = cols.filter(j => !inB.has(j) && z[j] < -EPS);
        if (!cand.length) return { status: "optimal" };
        let k;
        if (degLast) k = Math.min.apply(null, cand);
        else { k = cand[0]; for (const j of cand) if (z[j] < z[k] - EPS) k = j; }
        let best = null, r = -1;
        for (let i = 0; i < T.length; i++) {
          if (T[i][k] > EPS) {
            const q = T[i][N] / T[i][k];
            if (best === null || q < best - EPS || (Math.abs(q - best) <= EPS && basis[i] < basis[r])) { best = q; r = i; }
          }
        }
        if (r < 0) return { status: "unbounded", col: k };
        degLast = Math.abs(T[r][N]) <= EPS;
        if (opts.log) log.push({ phase, entering: names[k], leaving: names[basis[r]], pivot: T[r][k], ratio: best, degenerate: degLast });
        pivot(z, r, k);
        basis[r] = k;
        pivots++;
        if (opts.log) log[log.length - 1].objective = phase === 2 ? (lp.maximize === false ? -z[N] : z[N]) : -z[N];
      }
      throw new Error("iteration limit");
    }

    const art = [];
    for (let j = 0; j < N; j++) if (kind[j] === "art") art.push(j);
    let removed = false;
    if (art.length) {
      const cost1 = kind.map(t => (t === "art" ? -1 : 0));
      const z = zrow(cost1);
      const all = [];
      for (let j = 0; j < N; j++) all.push(j);
      runPhase(1, z, all);
      if (z[N] < -1e-7) return { status: "infeasible", pivots, log };
      for (let i = 0; i < T.length; i++) {
        if (kind[basis[i]] === "art") {
          let k = -1;
          for (let j = 0; j < N; j++) if (kind[j] !== "art" && Math.abs(T[i][j]) > EPS) { k = j; break; }
          if (k < 0) { T.splice(i, 1); basis.splice(i, 1); removed = true; i--; continue; }
          pivot(z, i, k); basis[i] = k; pivots++;
        }
      }
    }
    const cmax = lp.maximize === false ? lp.c.map(v => -v) : lp.c.slice();
    const cost2 = cmax.concat(new Array(N - n).fill(0));
    const cols = [];
    for (let j = 0; j < N; j++) if (kind[j] !== "art") cols.push(j);
    const z = zrow(cost2);
    const st = runPhase(2, z, cols);
    if (st.status === "unbounded") return { status: "unbounded", pivots, log, along: names[st.col] };
    const x = new Array(n).fill(0);
    basis.forEach((j, i) => { if (j < n) x[j] = Math.abs(T[i][N]) < EPS ? 0 : T[i][N]; });
    const zval = lp.maximize === false ? -z[N] : z[N];
    const res = { status: "optimal", x, z: zval, basis: basis.map(j => names[j]), pivots, log };
    if (opts.sensitivity !== false && !removed) res.sensitivity = sensitivity(lp, A0, b, sign, basis, cost2, kind, x, names);
    return res;
  }

  function inverse(M) {
    const k = M.length;
    const A = M.map((r, i) => r.concat(Array.from({ length: k }, (_, j) => (i === j ? 1 : 0))));
    for (let c = 0; c < k; c++) {
      let p = c;
      for (let r = c + 1; r < k; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      if (Math.abs(A[p][c]) < 1e-12) throw new Error("singular basis");
      [A[c], A[p]] = [A[p], A[c]];
      const pv = A[c][c];
      for (let j = 0; j < 2 * k; j++) A[c][j] /= pv;
      for (let r = 0; r < k; r++) {
        if (r !== c && A[r][c] !== 0) {
          const f = A[r][c];
          for (let j = 0; j < 2 * k; j++) A[r][j] -= f * A[c][j];
        }
      }
    }
    return A.map(r => r.slice(k));
  }

  function sensitivity(lp, A0, b0, sign, basis, cost, kind, x, names) {
    const m = lp.A.length, n = lp.c.length, N = kind.length;
    const B = A0.map(row => basis.map(j => row[j]));
    const Binv = inverse(B);
    const cB = basis.map(j => cost[j]);
    const y = [];
    for (let i = 0; i < m; i++) { let s = 0; for (let r = 0; r < m; r++) s += cB[r] * Binv[r][i]; y.push(s); }
    const xB = [];
    for (let r = 0; r < m; r++) { let s = 0; for (let i = 0; i < m; i++) s += Binv[r][i] * b0[i]; xB.push(s); }
    const inB = new Map(basis.map((j, r) => [j, r]));
    const ss = lp.maximize === false ? -1 : 1;
    const cols = [];
    for (let j = 0; j < N; j++) if (kind[j] !== "art") cols.push(j);
    const nonbasic = cols.filter(j => !inB.has(j));
    const d = {}, alpha = {};
    for (const j of cols) { let s = 0; for (let i = 0; i < m; i++) s += y[i] * A0[i][j]; d[j] = cost[j] - s; }
    for (const j of nonbasic) {
      alpha[j] = [];
      for (let r = 0; r < m; r++) { let s = 0; for (let i = 0; i < m; i++) s += Binv[r][i] * A0[i][j]; alpha[j].push(s); }
    }
    const variables = [];
    for (let j = 0; j < n; j++) {
      let dec, inc;
      if (inB.has(j)) {
        const r = inB.get(j);
        let lo = null, hi = null;
        for (const k of nonbasic) {
          const a = alpha[k][r];
          if (a > EPS) { const v = d[k] / a; if (lo === null || v > lo) lo = v; }
          else if (a < -EPS) { const v = d[k] / a; if (hi === null || v < hi) hi = v; }
        }
        dec = lo === null ? null : -lo; inc = hi;
      } else { dec = null; inc = -d[j]; }
      if (lp.maximize === false) [dec, inc] = [inc, dec];
      variables.push({ name: lp.varNames ? lp.varNames[j] : "x" + (j + 1), value: x[j], basic: inB.has(j),
        reducedCost: clean(ss * d[j]), allowIncrease: clean(inc), allowDecrease: clean(dec),
        lower: dec === null ? null : lp.c[j] - dec, upper: inc === null ? null : lp.c[j] + inc });
    }
    const constraints = [];
    for (let i = 0; i < m; i++) {
      let lhs = 0;
      for (let j = 0; j < n; j++) lhs += lp.A[i][j] * x[j];
      let lo = null, hi = null;
      for (let r = 0; r < m; r++) {
        const cb = Binv[r][i];
        if (cb > EPS) { const v = -xB[r] / cb; if (lo === null || v > lo) lo = v; }
        else if (cb < -EPS) { const v = -xB[r] / cb; if (hi === null || v < hi) hi = v; }
      }
      let dec = lo === null ? null : -lo, inc = hi;
      if (sign[i] === -1) [dec, inc] = [inc, dec];
      const s = lp.senses[i];
      const slack = s === "<=" ? lp.b[i] - lhs : s === ">=" ? lhs - lp.b[i] : 0;
      constraints.push({ name: lp.conNames ? lp.conNames[i] : "c" + (i + 1), sense: s, rhs: lp.b[i], lhs,
        slack: clean(slack), binding: Math.abs(slack) <= 1e-7, shadowPrice: clean(ss * sign[i] * y[i]),
        allowIncrease: clean(inc), allowDecrease: clean(dec),
        lower: dec === null ? null : lp.b[i] - dec, upper: inc === null ? null : lp.b[i] + inc });
    }
    return { variables, constraints, degenerate: xB.some(v => Math.abs(v) <= 1e-9) };
  }

  function clean(v) {
    if (v === null || v === undefined) return null;
    return Math.abs(v) < 1e-9 ? 0 : v;
  }

  function branchAndBound(lp, maxNodes) {
    maxNodes = maxNodes || 5000;
    const n = lp.c.length;
    const better = lp.maximize === false ? (a, b) => a < b - 1e-9 : (a, b) => a > b + 1e-9;
    let bestX = null, bestZ = null, nodes = 0;
    const stack = [[]];
    while (stack.length) {
      const extra = stack.pop();
      if (++nodes > maxNodes) break;
      const sub = { c: lp.c, maximize: lp.maximize,
        A: lp.A.concat(extra.map(e => e[0])), senses: lp.senses.concat(extra.map(e => e[1])),
        b: lp.b.concat(extra.map(e => e[2])) };
      const r = solve(sub, { sensitivity: false });
      if (r.status !== "optimal") continue;
      if (bestZ !== null && !better(r.z, bestZ)) continue;
      let pick = -1, score = 1;
      for (let j = 0; j < n; j++) {
        const f = r.x[j] - Math.floor(r.x[j] + 1e-9);
        if (f > 1e-7 && f < 1 - 1e-7 && Math.abs(f - 0.5) < score) { score = Math.abs(f - 0.5); pick = j; }
      }
      if (pick < 0) { bestX = r.x.map(v => Math.round(v)); bestZ = r.z; continue; }
      const fl = Math.floor(r.x[pick]);
      const e = new Array(n).fill(0); e[pick] = 1;
      stack.push(extra.concat([[e, ">=", fl + 1]]));
      stack.push(extra.concat([[e, "<=", fl]]));
    }
    return { status: bestX ? "optimal" : "infeasible", x: bestX, z: bestZ, nodes };
  }

  const api = { solve, branchAndBound };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.LPSolver = api;
})(typeof window !== "undefined" ? window : globalThis);
